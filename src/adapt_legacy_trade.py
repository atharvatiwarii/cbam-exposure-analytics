from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def main():
    p = argparse.ArgumentParser(
        description="Label existing HS7208 outputs as legacy descriptive trade data"
    )
    p.add_argument("--annual", default="data/published/steel_trade_annual_2022_2025.csv")
    p.add_argument("--monthly", default="data/published/steel_trade_monthly_2025.csv")
    p.add_argument("--output-dir", default="data/input/legacy_hs7208")
    a = p.parse_args()
    out = Path(a.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    for label, path in [("annual", a.annual), ("monthly", a.monthly)]:
        df = pd.read_csv(path, dtype={"product_code": "string"})
        df["classification_system"] = "HS4"
        df["classification_code"] = "7208"
        df["cbam_scope_status"] = "not_resolved_at_cn8"
        df["use_restriction"] = "descriptive_trade_only_not_for_product_level_cbam_cost_model"
        df.to_csv(out / f"legacy_hs7208_{label}.csv", index=False)
    print("Legacy HS7208 outputs copied with an explicit non-CN8 / non-exposure warning.")


if __name__ == "__main__":
    main()
