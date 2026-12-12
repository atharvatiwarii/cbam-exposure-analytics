from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from cbam_analytics.engine import calculate_exposure
from cbam_analytics.quality import partition_trade_for_exposure
from cbam_analytics.warehouse import load_csv_tables

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data" / "input"
REF = ROOT / "data" / "reference"
OUT = ROOT / "data" / "published"
DB = ROOT / "data" / "warehouse" / "cbam_analytics.duckdb"


def main():
    p = argparse.ArgumentParser(description="Build CBAM steel exposure screening outputs")
    p.add_argument("--trade", default=str(INPUT / "trade_cn8_annual.csv"))
    p.add_argument("--scope", default=str(REF / "cn8_scope.csv"))
    p.add_argument("--defaults", default=str(REF / "emissions_defaults.csv"))
    p.add_argument("--benchmarks", default=str(REF / "cbam_benchmarks.csv"))
    p.add_argument("--factors", default=str(REF / "regulatory_factors.csv"))
    p.add_argument("--scenarios", default=str(REF / "scenarios.csv"))
    p.add_argument("--credits", default=str(INPUT / "origin_carbon_price_credits.csv"))
    args = p.parse_args()
    paths = {
        "trade_input": args.trade,
        "scope_input": args.scope,
        "defaults_input": args.defaults,
        "benchmarks_input": args.benchmarks,
        "factors_input": args.factors,
        "scenarios_input": args.scenarios,
    }
    read = lambda key: pd.read_csv(paths[key], dtype={"cn_code": "string"})
    credits = (
        pd.read_csv(args.credits, dtype={"cn_code": "string"})
        if Path(args.credits).exists()
        else None
    )
    OUT.mkdir(parents=True, exist_ok=True)
    raw_trade = read("trade_input")
    eligible_trade, excluded_trade = partition_trade_for_exposure(raw_trade)
    if eligible_trade.empty:
        raise SystemExit("No eligible trade rows remain after physical-quantity/CN8 quality checks")
    eligible_path = OUT / "trade_cn8_annual_exposure_eligible.csv"
    excluded_path = OUT / "cbam_trade_exclusions.csv"
    eligible_trade.to_csv(eligible_path, index=False)
    excluded_trade.to_csv(excluded_path, index=False)
    result = calculate_exposure(
        eligible_trade,
        read("scope_input"),
        read("defaults_input"),
        read("benchmarks_input"),
        read("factors_input"),
        read("scenarios_input"),
        credits,
    )
    result.to_csv(OUT / "cbam_steel_exposure_by_cn8_scenario.csv", index=False)
    tables = {
        **paths,
        "trade_eligible_input": eligible_path,
        "trade_exclusions": excluded_path,
        "exposure_input": OUT / "cbam_steel_exposure_by_cn8_scenario.csv",
    }
    if Path(args.credits).exists():
        tables["origin_credit_input"] = args.credits
    tables = {k: str(v) for k, v in tables.items()}
    load_csv_tables(DB, tables)
    print(f"Rows written: {len(result):,}")
    print(f"CSV: {OUT / 'cbam_steel_exposure_by_cn8_scenario.csv'}")
    print(f"DuckDB: {DB}")
    print(f"Trade rows excluded for quality review: {len(excluded_trade):,}")
    print(f"Exclusion file: {excluded_path}")
    print("Adjusted cost is NULL where verified origin-price-credit input is absent.")


if __name__ == "__main__":
    main()
