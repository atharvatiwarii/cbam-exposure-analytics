# India-EU Steel CBAM Exposure Analytics

An end-to-end **screening and scenario analytics framework** combining EU-reported steel trade, versioned CN8 scope mapping, definitive-period CBAM emissions defaults, free-allocation benchmark inputs, certificate-price scenarios and DuckDB/dbt/Tableau outputs.

> **Important:** this repository bundle is a reproducible analytical framework. It does not ship a completed official CN8 scope mapping, official emissions defaults or benchmark values, installation-level Indian emissions, or certified Indian carbon-price deductions. Those source-controlled inputs must be extracted from the cited official material and reviewed. The model deliberately fails closed where validated inputs are missing. It is not a legal compliance calculator.

## Scope
- Origin: India (`IN`)
- Destination: EU-27
- Sector: iron and steel
- Trade source: Eurostat Comext `DS-045409`
- Historical window: 2022-2025
- Classification: annual CN8 codes and nomenclature version
- BI: Tableau
- Engineering: Python, Pandas, DuckDB, dbt, pytest

## Install

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -e .
```

Use the same Python environment for terminal commands and VS Code. On the project owner's Mac the known Conda interpreter was `/opt/miniconda3/envs/cbam-analytics/bin/python`.

## Included historical descriptive trade extracts

The bundle includes `data/published/steel_trade_annual_2022_2025.csv` and `data/published/steel_trade_monthly_2025.csv`, reproduced from the user's previously validated Eurostat Comext HS 7208 extracts. They support the current Tableau trade charts. They are explicitly descriptive HS4 aggregates and **must not** be allocated across CN8 products or used to calculate CBAM product exposure. The annual and monthly 2025 value totals differ by EUR 2; the physical mass reconciles exactly. See `data/published/README.md`.

## Inputs

1. `data/input/trade_cn8_annual.csv` - Eurostat CN8 trade at one row per reference year x reporter x partner x flow x CN8 x CN version. Use `trade_cn8_annual_TEMPLATE.csv` as schema.
2. `data/reference/cn8_scope.csv` - built from annual CN nomenclature and legal prefixes; only rows with `mapping_status=validated` enter the engine.
3. `data/reference/emissions_defaults.csv` - official base total emissions by aggregated goods category, origin, production route and effective year.
4. `data/reference/cbam_benchmarks.csv` - official default CBAM benchmark by goods category, production route and effective year.
5. `data/reference/regulatory_factors.csv` - model-year CBAM factor, CSCF, and statutory default mark-up.
6. `data/reference/scenarios.csv` - route, emissions and certificate-price sensitivity assumptions.
7. `data/input/origin_carbon_price_credits.csv` - optional verified origin carbon-price credit expressed in certificate-equivalent units after applying the current legal method.

Never allocate a HS4 total across descendant CN8 rows. Never add the EU27_2020 aggregate to 27 member-state reporters.

## Extract CN8 trade data

After the official CN8 nomenclature and CBAM mapping have been reviewed, mark only approved code/year records as `mapping_status=validated`. The extractor requests Comext data in bounded product batches and preserves each raw JSON response and query metadata. Example for an EU-27 aggregate series:

```bash
python src/extract_comext_cn8.py --years 2022,2023,2024,2025 --reporters EU27_2020
```

For country-level reporting, use the 27 member-state reporter codes in a separate call; do not combine those rows with `EU27_2020` when reporting a total. The extractor stores observation status fields and a raw response cache. Rows with missing quantities or positive value and zero quantity are written to `data/published/cbam_trade_exclusions.csv` by the exposure build and are not modelled as zero emissions.

## Build CN8 scope candidates

Obtain the official annual CN nomenclature CSV and prepare `cn_nomenclature_2025.csv`, with columns `cn_code,cn_version_year,cn_description`. Enter the exact legal Annex CN entries/prefixes in `cbam_legal_prefixes.csv`. Add exclusions and conditional coverage notes to `cbam_exclusions.csv` / source review. Then run:

```bash
python src/build_cn8_scope.py --year 2025
```

This outputs pending-review candidates. A competent human/legal review must mark rows validated. A prefix match is not by itself a completed legal scope decision.

## Run calculation

Copy templates to operational filenames after populating them from official sources. Then:

```bash
python src/build_exposure.py
```

The pipeline writes `data/published/cbam_steel_exposure_by_cn8_scenario.csv` and `data/warehouse/cbam_analytics.duckdb`.

The calculation implements: default emissions with statutory mark-up; SEFA = CBAM factor x CSCF x default CBAM benchmark; FAA = SEFA x imported mass; emissions less FAA; certificate price; gross and after-FAA costs. The final adjusted cost is NULL unless a verified origin-credit row exists.

## Run tests

```bash
pytest -q
ruff check src tests
```

Synthetic test fixtures are not official regulatory data and must never be presented as project findings.

## dbt

Copy `dbt_cbam/profiles.yml.example` to `~/.dbt/profiles.yml`, adjust the DuckDB path, then run:

```bash
cd dbt_cbam
dbt debug
dbt build
```

The Python engine calculates row-level exposure. dbt provides typed staging and Tableau-ready product/scenario marts.

## Tableau

Connect Tableau to the published CSV or DuckDB marts. Recommended dashboards:
1. Executive overview.
2. Trade intelligence (annual and monthly).
3. CN8 product scope.
4. Emissions assumptions / route comparison.
5. Cost exposure and free-allocation effect.
6. Scenario sensitivity.
7. Data quality and methodology.

Use `adjusted_cbam_cost_estimate_eur` only where it is non-null. Use `cost_after_free_allocation_before_origin_credit_eur` when origin-credit evidence is not supplied, and label it accordingly. Do not label either screening field a legal liability.

## Key regulatory sources
- Regulation (EU) 2023/956, as amended by Regulation (EU) 2025/2083.
- Commission Implementing Regulation (EU) 2025/2547: embedded-emissions methodology.
- Commission Implementing Regulation (EU) 2025/2620: free-allocation adjustment.
- Commission Implementing Regulation (EU) 2025/2621, corrected by (EU) 2026/1740: default values.
- Commission Implementing Regulation (EU) 2025/2548: CBAM certificate price methodology.
- Commission Implementing Regulation (EU) 2026/2498: third-country carbon-price credit evidence and conversion.
- Eurostat Comext DS-045409.

See `docs/USER_MANUAL_CONTENT.md` and `docs/METHODOLOGY.md` for details.

Generate a route/sensitivity matrix after choosing the appropriate price anchor:

```bash
python src/generate_scenarios.py --base-price 82.32 --model-year 2026 \\
  --regulatory-reference-date 2026-12-12 \\
  --defaults data/reference/emissions_defaults.csv \\
  --price-reference "Commission published CBAM certificate price 2026-Q3 (scenario anchor only)"
```

The €82.32 Q3 2026 value is an official published quarterly certificate price, but using it as a single anchor for a broad annual/historical portfolio is a scenario choice, not a statement that it is the correct price for every trade period.
