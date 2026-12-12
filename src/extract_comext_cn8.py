from __future__ import annotations

import argparse
import hashlib
import json
import logging
import time
from datetime import UTC, datetime
from itertools import product
from pathlib import Path
from typing import Any

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "comext_cn8"
OUT = ROOT / "data" / "input" / "trade_cn8_annual.csv"
API_URL = "https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409"
INDICATORS = ("VALUE_IN_EUROS", "QUANTITY_IN_100KG")

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
LOG = logging.getLogger("extract_comext_cn8")


def make_session() -> requests.Session:
    retry = Retry(
        total=4,
        connect=3,
        read=3,
        status=4,
        backoff_factor=1.0,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"GET"}),
        respect_retry_after_header=True,
        raise_on_status=False,
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers.update({"User-Agent": "cbam-steel-analytics/1.0"})
    return session


def _ordered_codes(dimension: dict[str, Any]) -> list[str]:
    index = dimension.get("category", {}).get("index", {})
    if isinstance(index, dict):
        return [code for code, _ in sorted(index.items(), key=lambda item: item[1])]
    if isinstance(index, list):
        return list(index)
    raise ValueError("JSON-stat dimension does not contain a supported category index")


def decode_jsonstat(payload: dict[str, Any]) -> pd.DataFrame:
    """Decode a dense or sparse JSON-stat 2.0 response into long observations."""
    if "id" not in payload or "size" not in payload or "dimension" not in payload:
        raise ValueError("Response is not a recognised JSON-stat dataset")
    ids = payload["id"]
    sizes = payload["size"]
    if len(ids) != len(sizes):
        raise ValueError("JSON-stat id and size dimensions have different lengths")
    dimensions = payload["dimension"]
    code_lists = [_ordered_codes(dimensions[dim]) for dim in ids]
    for dim, declared, codes in zip(ids, sizes, code_lists, strict=True):
        if int(declared) != len(codes):
            raise ValueError(f"JSON-stat size mismatch for dimension {dim}")

    def get_cell(container: Any, flat_index: int) -> Any:
        if container is None:
            return None
        if isinstance(container, dict):
            return container.get(str(flat_index))
        if isinstance(container, list):
            return container[flat_index] if flat_index < len(container) else None
        raise ValueError("Unsupported JSON-stat value/status container")

    value_container = payload.get("value")
    status_container = payload.get("status")
    rows: list[dict[str, Any]] = []
    coordinates = product(*(range(int(size)) for size in sizes))
    for flat_index, coord in enumerate(coordinates):
        value = get_cell(value_container, flat_index)
        status = get_cell(status_container, flat_index)
        if value is None and status is None:
            continue
        row = {
            dim: code_lists[i][position]
            for i, (dim, position) in enumerate(zip(ids, coord, strict=True))
        }
        row["observation_value"] = value
        row["observation_status"] = status
        rows.append(row)
    return pd.DataFrame(rows)


def load_validated_codes(scope_path: Path, year: int) -> list[str]:
    scope = pd.read_csv(scope_path, dtype={"cn_code": "string"})
    required = {"cn_code", "cn_version_year", "cbam_covered_flag", "mapping_status"}
    missing = required - set(scope.columns)
    if missing:
        raise ValueError(f"Scope file missing required columns: {sorted(missing)}")
    scope["cn_version_year"] = pd.to_numeric(scope["cn_version_year"], errors="raise").astype(int)
    flag = scope["cbam_covered_flag"].astype(str).str.lower().isin(["true", "1", "yes"])
    valid = scope[(scope.cn_version_year == year) & flag & (scope.mapping_status == "validated")]
    codes = sorted(set(valid.cn_code.dropna().astype(str).str.replace(" ", "", regex=False)))
    if not codes:
        raise ValueError(f"No validated CBAM CN8 codes found for nomenclature year {year}")
    if not all(len(code) == 8 and code.isdigit() for code in codes):
        raise ValueError("All scope identifiers must be exact eight-digit CN8 strings")
    return codes


def fetch_chunk(
    session: requests.Session,
    reporter: str,
    year_start: int,
    year_end: int,
    codes: list[str],
    chunk_number: int,
    cache_dir: Path,
    pause_seconds: float,
) -> pd.DataFrame:
    cache_dir.mkdir(parents=True, exist_ok=True)
    safe_reporter = reporter.replace("/", "_")
    batch_hash = hashlib.sha256(",".join(codes).encode("utf-8")).hexdigest()[:12]
    stem = f"DS045409_{safe_reporter}_{year_start}_{year_end}_chunk_{chunk_number:04d}_{batch_hash}"
    raw_path = cache_dir / f"{stem}.json"
    metadata_path = cache_dir / f"{stem}_metadata.json"
    params = {
        "format": "JSON",
        "lang": "EN",
        "freq": "A",
        "reporter": reporter,
        "partner": "IN",
        "product": ",".join(codes),
        "flow": "1",
        "indicators": ",".join(INDICATORS),
        "sinceTimePeriod": str(year_start),
        "untilTimePeriod": str(year_end),
    }

    if raw_path.exists():
        payload = json.loads(raw_path.read_text(encoding="utf-8"))
        LOG.info("Using cached response: %s", raw_path.name)
    else:
        response = session.get(API_URL, params=params, timeout=(20, 180))
        response.raise_for_status()
        payload = response.json()
        if payload.get("error"):
            raise RuntimeError(f"Eurostat API error: {payload['error']}")
        raw_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        metadata = {
            "source": "Eurostat Comext",
            "dataset": "DS-045409",
            "endpoint": API_URL,
            "query_parameters": params,
            "retrieved_at_utc": datetime.now(UTC).isoformat(),
            "raw_file": str(raw_path.relative_to(ROOT)),
        }
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        time.sleep(pause_seconds)

    frame = decode_jsonstat(payload)
    required_dims = {"reporter", "partner", "product", "flow", "indicators"}
    if not required_dims.issubset(frame.columns):
        raise ValueError(
            f"Response is missing expected dimensions: {sorted(required_dims - set(frame.columns))}"
        )
    if "time" not in frame.columns and "time_period" not in frame.columns:
        raise ValueError("Response is missing the expected time dimension")
    if "time_period" in frame.columns and "time" not in frame.columns:
        frame = frame.rename(columns={"time_period": "time"})
    frame["chunk_raw_file"] = str(raw_path.relative_to(ROOT))
    frame["reporter_query"] = reporter
    return frame


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract validated CN8 steel imports from Eurostat Comext"
    )
    parser.add_argument("--scope", default=str(ROOT / "data/reference/cn8_scope.csv"))
    parser.add_argument("--years", default="2022,2023,2024,2025")
    parser.add_argument(
        "--reporters",
        default="EU27_2020",
        help="Comma-separated Eurostat reporter codes. Use EU27_2020 OR member states, not both in combined totals.",
    )
    parser.add_argument("--batch-size", type=int, default=100)
    parser.add_argument("--pause", type=float, default=1.0)
    parser.add_argument("--output", default=str(OUT))
    parser.add_argument("--raw-dir", default=str(RAW))
    args = parser.parse_args()
    if not 1 <= args.batch_size <= 500:
        raise SystemExit("--batch-size must be between 1 and 500")
    years = sorted({int(v.strip()) for v in args.years.split(",") if v.strip()})
    reporters = [v.strip() for v in args.reporters.split(",") if v.strip()]
    if not years or not reporters:
        raise SystemExit("At least one year and reporter are required")

    pieces: list[pd.DataFrame] = []
    with make_session() as session:
        for year in years:
            codes = load_validated_codes(Path(args.scope), year)
            chunks = [codes[i : i + args.batch_size] for i in range(0, len(codes), args.batch_size)]
            for reporter in reporters:
                for chunk_no, code_chunk in enumerate(chunks, start=1):
                    LOG.info(
                        "Fetching reporter=%s year=%s codes=%s/%s",
                        reporter,
                        year,
                        chunk_no,
                        len(chunks),
                    )
                    frame = fetch_chunk(
                        session,
                        reporter,
                        year,
                        year,
                        code_chunk,
                        chunk_no,
                        Path(args.raw_dir),
                        args.pause,
                    )
                    frame = frame[
                        (frame.reporter.astype(str) == reporter)
                        & (frame.partner.astype(str) == "IN")
                        & (frame.flow.astype(str) == "1")
                    ]
                    pieces.append(frame)

    if not pieces:
        raise RuntimeError("No Comext observations were retrieved")
    long = pd.concat(pieces, ignore_index=True)
    long["observation_value"] = pd.to_numeric(long["observation_value"], errors="coerce")
    key = ["reporter", "partner", "product", "flow", "time"]
    if long.duplicated(key + ["indicators"]).any():
        raise ValueError("Duplicate Comext observation grain after cache/query union")
    pivot = long.pivot(index=key, columns="indicators", values="observation_value").reset_index()
    status_pivot = long.pivot(
        index=key, columns="indicators", values="observation_status"
    ).reset_index()
    status_pivot = status_pivot.rename(
        columns={
            "VALUE_IN_EUROS": "value_status",
            "QUANTITY_IN_100KG": "quantity_status",
        }
    )
    pivot.columns.name = None
    status_pivot.columns.name = None
    pivot = pivot.merge(
        status_pivot[key + ["value_status", "quantity_status"]],
        on=key,
        how="left",
        validate="one_to_one",
    )
    pivot = pivot.rename(
        columns={
            "reporter": "reporter_code",
            "partner": "partner_code",
            "product": "cn_code",
            "flow": "flow_code",
            "time": "reference_year",
            "VALUE_IN_EUROS": "trade_value_eur",
            "QUANTITY_IN_100KG": "quantity_100kg",
        }
    )
    pivot["reference_year"] = pd.to_numeric(pivot["reference_year"], errors="raise").astype(int)
    pivot["cn_version_year"] = pivot["reference_year"]
    pivot["flow_code"] = "IMPORT"
    pivot["source_id"] = "EUROSTAT_COMEXT"
    pivot["source_dataset_code"] = "DS-045409"
    pivot["source_status"] = ""
    pivot["retrieved_at_utc"] = datetime.now(UTC).isoformat()
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    pivot.to_csv(out, index=False)
    LOG.info("Wrote %s CN8 trade rows to %s", len(pivot), out)
    LOG.info("Raw query responses retained at %s", args.raw_dir)
    LOG.warning(
        "Confirm the Comext time dimension and nomenclature mapping vintage before modelling; unresolved rows stay out of CBAM calculations."
    )


if __name__ == "__main__":
    main()
