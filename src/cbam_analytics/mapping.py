from __future__ import annotations

import pandas as pd

REQUIRED_NOMENCLATURE = {"cn_code", "cn_version_year", "cn_description"}
REQUIRED_PREFIXES = {"legal_cn_prefix", "aggregated_goods_category", "legal_reference"}


def build_cn8_scope(
    nomenclature: pd.DataFrame, legal_prefixes: pd.DataFrame, exclusions: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Expand legal CN prefixes against a year-specific CN8 nomenclature.

    Every expanded row starts as pending_review. A human/legal review must set
    mapping_status='validated' before the exposure model will include it.
    This deliberately avoids treating broad prefixes as automatically in-scope.
    """
    missing_n = REQUIRED_NOMENCLATURE - set(nomenclature.columns)
    missing_p = REQUIRED_PREFIXES - set(legal_prefixes.columns)
    if missing_n or missing_p:
        raise ValueError(
            f"Missing columns: nomenclature={sorted(missing_n)}, prefixes={sorted(missing_p)}"
        )
    n = nomenclature.copy()
    p = legal_prefixes.copy()
    n["cn_code"] = n["cn_code"].astype(str).str.replace(" ", "", regex=False)
    p["legal_cn_prefix"] = p["legal_cn_prefix"].astype(str).str.replace(" ", "", regex=False)
    if not n["cn_code"].str.fullmatch(r"\d{8}").all():
        raise ValueError("All nomenclature cn_code values must be eight digits")
    if n.duplicated(["cn_code", "cn_version_year"]).any():
        raise ValueError("Annual CN nomenclature must be unique by CN8 and version year")
    if not p["legal_cn_prefix"].str.fullmatch(r"\d{2,8}").all():
        raise ValueError("Legal CN prefixes must contain 2 to 8 digits without separators")
    if p["legal_reference"].fillna("").astype(str).str.strip().eq("").any():
        raise ValueError("Each legal CN prefix must include a legal_reference")
    rows = []
    for pref in p.to_dict("records"):
        prefix = pref["legal_cn_prefix"]
        matched = n[n["cn_code"].str.startswith(prefix)]
        for rec in matched.to_dict("records"):
            rows.append(
                {
                    "cn_code": rec["cn_code"],
                    "cn_version_year": int(rec["cn_version_year"]),
                    "cn_description": rec["cn_description"],
                    "aggregated_goods_category": pref["aggregated_goods_category"],
                    "cbam_covered_flag": True,
                    "mapping_status": "pending_review",
                    "legal_cn_prefix": prefix,
                    "legal_reference": pref["legal_reference"],
                    "coverage_note": pref.get("coverage_note", ""),
                    "scope_version": pref.get("scope_version", ""),
                }
            )
    result = pd.DataFrame(rows)
    if result.empty:
        return pd.DataFrame(
            columns=[
                "cn_code",
                "cn_version_year",
                "cn_description",
                "aggregated_goods_category",
                "cbam_covered_flag",
                "mapping_status",
                "legal_cn_prefix",
                "legal_reference",
                "coverage_note",
                "scope_version",
            ]
        )
    if exclusions is not None and not exclusions.empty:
        ex = exclusions.copy()
        missing_ex = {"cn_code", "cn_version_year"} - set(ex.columns)
        if missing_ex:
            raise ValueError(f"Exclusions missing required columns: {sorted(missing_ex)}")
        ex["cn_code"] = ex["cn_code"].astype(str).str.replace(" ", "", regex=False)
        if not ex["cn_code"].str.fullmatch(r"\d{8}").all():
            raise ValueError("Excluded cn_code values must be exact eight-digit strings")
        keys = set(zip(ex["cn_code"], ex["cn_version_year"].astype(int)))
        mask = [(r.cn_code, int(r.cn_version_year)) not in keys for r in result.itertuples()]
        result = result.loc[mask].copy()
    dup = result.duplicated(["cn_code", "cn_version_year"], keep=False)
    if dup.any():
        raise ValueError(
            "Overlapping legal prefixes created duplicate CN8/year mappings; resolve explicitly"
        )
    return result.sort_values(["cn_version_year", "cn_code"]).reset_index(drop=True)
