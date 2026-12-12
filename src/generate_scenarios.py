from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from cbam_analytics.scenarios import generate_scenario_grid

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create sensitivities for source-supported steel production routes"
    )
    parser.add_argument(
        "--base-price",
        type=float,
        required=True,
        help="User-selected certificate price anchor (EUR/tCO2e)",
    )
    parser.add_argument("--model-year", type=int, default=2026)
    parser.add_argument(
        "--regulatory-reference-date",
        required=True,
        help="Date whose rules/defaults/benchmarks are used (YYYY-MM-DD)",
    )
    parser.add_argument("--model-version", default="1.0.0")
    parser.add_argument(
        "--price-reference",
        required=True,
        help="Exact published price period/source or documented assumption",
    )
    parser.add_argument(
        "--defaults",
        default=str(ROOT / "data/reference/emissions_defaults.csv"),
        help="Validated emissions-default input containing route/source references",
    )
    parser.add_argument("--output", default=str(ROOT / "data/reference/scenarios.csv"))
    args = parser.parse_args()

    defaults = pd.read_csv(args.defaults, dtype={"country_of_production": "string"})
    required = {
        "aggregated_goods_category",
        "country_of_production",
        "production_route",
        "effective_year_start",
        "effective_year_end",
        "record_status",
        "source_regulation",
        "source_table_reference",
    }
    missing = required - set(defaults.columns)
    if missing:
        raise SystemExit(f"Defaults file missing columns: {sorted(missing)}")
    valid = defaults[
        (defaults.country_of_production.astype(str).isin(["IN", "OTHER"]))
        & (defaults.record_status == "validated")
        & (defaults.effective_year_start <= args.model_year)
        & (defaults.effective_year_end >= args.model_year)
    ].copy()
    if not valid.empty:
        valid["_origin_priority"] = valid["country_of_production"].map({"IN": 0, "OTHER": 1})
        valid = valid.sort_values("_origin_priority").drop_duplicates(
            ["aggregated_goods_category", "production_route"], keep="first"
        )
    if valid.empty:
        raise SystemExit("No validated India emissions-default routes exist for this model year")
    refs = {}
    for row in valid.itertuples(index=False):
        route = str(row.production_route)
        reference = f"{row.source_regulation} | {row.source_table_reference}"
        if route in refs and refs[route] != reference:
            refs[route] = refs[route] + "; " + reference
        else:
            refs[route] = reference
    frame = generate_scenario_grid(
        args.base_price,
        args.model_year,
        list(refs),
        refs,
        args.regulatory_reference_date,
        args.model_version,
    )
    frame["price_anchor_reference"] = args.price_reference
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(args.output, index=False)
    print(
        f"Wrote {len(frame)} sensitivities for {len(refs)} validated source-supported routes to {args.output}"
    )
    print(
        "Route choices come from validated India defaults; multipliers are assumptions, not forecasts."
    )


if __name__ == "__main__":
    main()
