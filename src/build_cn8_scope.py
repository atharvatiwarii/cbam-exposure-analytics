from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from cbam_analytics.mapping import build_cn8_scope

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description="Expand legal CN prefixes to annual CN8 codes")
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--nomenclature", default=None)
    p.add_argument("--prefixes", default=str(ROOT / "data/reference/cbam_legal_prefixes.csv"))
    p.add_argument("--exclusions", default=str(ROOT / "data/reference/cbam_exclusions.csv"))
    p.add_argument("--output", default=str(ROOT / "data/reference/cn8_scope.csv"))
    a = p.parse_args()
    nom = Path(a.nomenclature or ROOT / f"data/reference/cn_nomenclature_{a.year}.csv")
    n = pd.read_csv(nom, dtype={"cn_code": "string"})
    n = n[n.cn_version_year == a.year]
    prefixes = pd.read_csv(a.prefixes, dtype={"legal_cn_prefix": "string"})
    exclusions = (
        pd.read_csv(a.exclusions, dtype={"cn_code": "string"})
        if Path(a.exclusions).exists()
        else None
    )
    out = build_cn8_scope(n, prefixes, exclusions)
    Path(a.output).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(a.output, index=False)
    print(
        f"Expanded {len(out)} CN8 rows for nomenclature year {a.year}; all are pending legal review."
    )


if __name__ == "__main__":
    main()
