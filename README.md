# India–EU Steel CBAM Exposure Analytics

A data analytics project exploring India's steel exports to the European Union and their potential exposure to the EU Carbon Border Adjustment Mechanism (CBAM).

The project combines international trade data, product classification, carbon-emissions assumptions, CBAM cost modelling, scenario analysis and interactive business intelligence to create a reproducible analytical framework.

## Project Overview

The European Union's Carbon Border Adjustment Mechanism (CBAM) introduces a carbon-pricing mechanism for certain imported goods, including iron and steel products.

This project focuses on understanding how India's steel exports to the EU may be affected by this mechanism.

It aims to analyse historical trade patterns, identify products within the applicable CBAM scope, estimate embedded emissions using appropriate regulatory defaults, and model potential carbon-cost exposure under different assumptions.

The project covers India-to-EU steel trade from 2022 to 2025, with a modelling framework designed around the definitive CBAM period beginning in 2026.

**Important:** This repository contains the analytical framework, code, documentation, templates and historical descriptive trade extracts. The complete CN8-level CBAM product mapping and all verified regulatory inputs are still being developed and validated. The project does not claim to calculate actual installation-level emissions or legally payable CBAM liabilities.

## Project Objectives

- Analyse India's steel export trends to EU member states.
- Study historical trade value, quantity and indicative unit values.
- Map products using annual EU Combined Nomenclature (CN8) classifications.
- Identify products covered by CBAM legislation.
- Incorporate applicable emissions defaults and CBAM benchmarks.
- Estimate embedded emissions and free-allocation adjustments.
- Model indicative carbon-cost exposure.
- Compare alternative production routes and market scenarios.
- Build analytical datasets suitable for Tableau dashboards.
- Maintain transparent data-quality checks and reproducible calculations.

## Technology Stack

| Area | Tools |
|---|---|
| Programming | Python |
| Data analysis | Pandas, NumPy |
| Data extraction | Eurostat Comext API |
| Database | DuckDB |
| Data transformation | dbt |
| Data validation | Pytest, Ruff |
| Visualisation | Tableau |
| Version control | Git, GitHub |

## Data Sources

The project uses the following sources:

**1. Eurostat Comext**

Primary source for EU-reported international trade data.

- Dataset: `DS-045409`
- Trade direction: Imports
- Origin: India
- Destination: EU-27
- Historical period: 2022–2025
- Product classification: CN8

**2. UN Comtrade**

Used as a secondary source for cross-checking trade statistics and investigating discrepancies.

**3. European Union CBAM legislation**

Used to establish the regulatory framework, including product coverage, emissions defaults, CBAM benchmarks, free-allocation adjustments and certificate-price methodology.

**4. EU Combined Nomenclature**

Used to identify product codes and maintain classification consistency across different years.

All regulatory assumptions and reference inputs are intended to retain their source documents, effective periods and validation status.

## Project Structure

```text
cbam-exposure-analytics/
│
├── config/
│   └── project.yml
│
├── data/
│   ├── input/
│   │   ├── README.md
│   │   ├── trade_cn8_annual_TEMPLATE.csv
│   │   └── origin_carbon_price_credits_TEMPLATE.csv
│   │
│   ├── published/
│   │   ├── steel_trade_annual_2022_2025.csv
│   │   └── steel_trade_monthly_2025.csv
│   │
│   ├── raw/
│   ├── reference/
│   └── warehouse/
│
├── dbt_cbam/
│   ├── models/
│   │   ├── staging/
│   │   └── marts/
│   ├── tests/
│   ├── dbt_project.yml
│   └── profiles.yml.example
│
├── docs/
│   ├── DATA_INPUT_REGISTER.md
│   ├── METHODOLOGY.md
│   ├── TABLEAU_INTEGRATION.md
│   ├── VALIDATION_STATUS.md
│   └── India_EU_Steel_CBAM_Analytics_User_Manual_Interview_Guide.pdf
│
├── src/
│   ├── cbam_analytics/
│   │   ├── engine.py
│   │   ├── mapping.py
│   │   ├── quality.py
│   │   ├── scenarios.py
│   │   └── warehouse.py
│   │
│   ├── extract_comext_cn8.py
│   ├── extract_trade.py
│   ├── build_cn8_scope.py
│   ├── build_exposure.py
│   ├── generate_scenarios.py
│   ├── adapt_legacy_trade.py
│   └── prepare_eurostat.py
│
├── tableau/
│   └── README.md
│
├── tests/
│
├── README.md
├── requirements.txt
└── pyproject.toml
```

## Analytical Methodology

The project is organised into the following stages.

### 1. Trade Data Collection

Trade statistics are obtained from Eurostat Comext.

The intended data grain is:

`Reference year × Reporter × Partner × Flow × CN8 × CN nomenclature year`

Trade values and quantities are retained with their source units and data-quality information.

Quantity reported in units of 100 kg is converted into tonnes using a multiplier of 0.1.

EU27 aggregate observations and individual member-state observations are maintained separately to avoid double counting.

### 2. Product Classification and CBAM Scope

Products are identified using annual CN8 classifications.

Legal CBAM product coverage is mapped against the relevant CN codes, including exclusions and conditional coverage.

Unreviewed product mappings remain pending. A simple prefix match is not treated as sufficient legal validation.

### 3. Emissions Modelling

Embedded emissions are estimated using applicable regulatory default values and production-route assumptions.

The framework is designed to distinguish between:

- Official default emissions values.
- Actual installation-level emissions.
- Production-route assumptions.
- Statutory default-value markups.

No actual Indian installation emissions are assumed or invented.

### 4. CBAM Cost Modelling

The calculation framework considers:

- Estimated embedded emissions.
- CBAM certificate prices.
- Applicable CBAM factors.
- Cross-Sectoral Correction Factor (CSCF).
- CBAM benchmark values.
- Free-allocation adjustments.
- Eligible carbon prices paid in the country of origin.

The free-allocation adjustment is modelled using:

`SEFA = CBAM Factor × CSCF × CBAM Benchmark`

`FAA = SEFA × Imported Quantity`

The framework distinguishes gross carbon-cost proxies from costs after free-allocation adjustments.

The final adjusted cost remains unavailable unless eligible origin-country carbon-price credit information has been supplied and verified.

### 5. Scenario Analysis

Alternative scenarios are used to examine sensitivity to emissions assumptions, production routes and certificate prices.

Scenario multipliers are identified as analytical assumptions, not official forecasts.

Historical results using definitive-period methodology are treated as retrospective or counterfactual estimates, not historical CBAM liabilities.

### 6. Data Warehouse and Business Intelligence

DuckDB provides the local analytical warehouse.

dbt is used to organise staging models, analytical marts and data-quality tests.

Tableau is used for interactive reporting and visualisation.

## Historical Trade Analysis

The repository currently includes descriptive trade extracts for HS 7208:

- Annual trade statistics for 2022–2025.
- Monthly trade statistics for 2025.

These datasets support the initial historical trade analysis and Tableau development.

They are HS4-level aggregates. They must not be distributed artificially across individual CN8 products or used directly for product-level CBAM exposure calculations.

The CN8-level trade extraction and validation process is being developed separately.

## Installation and Setup

### Requirements

- Python 3.11 or later.
- Git.
- DuckDB.
- dbt with the DuckDB adapter.
- Tableau Desktop or Tableau Public for visualisation.

### 1. Clone the repository

```bash
git clone https://github.com/atharvatiwarii/cbam-exposure-analytics.git

cd cbam-exposure-analytics
```

### 2. Create a Python environment

```bash
python -m venv .venv
```

Activate it on macOS:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip

pip install -r requirements.txt

pip install -e .
```

### 4. Run automated tests

```bash
python -m pytest -v
```

### 5. Run code-quality checks

```bash
ruff check src tests

ruff format --check src tests
```

## DuckDB and dbt Setup

Create the warehouse directory:

```bash
mkdir -p data/warehouse
```

Copy the example dbt profile:

```bash
cp dbt_cbam/profiles.yml.example dbt_cbam/profiles.yml
```

Check the DuckDB database path in `dbt_cbam/profiles.yml` and ensure it points to:

```text
data/warehouse/cbam_analytics.duckdb
```

Validate the connection:

```bash
dbt debug --project-dir dbt_cbam --profiles-dir dbt_cbam
```

Parse the project:

```bash
dbt parse --project-dir dbt_cbam --profiles-dir dbt_cbam
```

Compile the models:

```bash
dbt compile --project-dir dbt_cbam --profiles-dir dbt_cbam
```

The dbt transformations should be executed after the Python exposure pipeline has generated the required input table.

## Validation

The current integrated project framework has passed the following local checks:

- 25 automated Python tests.
- Ruff lint validation.
- Ruff formatting validation.
- DuckDB connection test.
- dbt project parsing.
- Discovery of all three dbt models.
- SQL model compilation.

These checks validate the current software framework. They do not establish that all official CN8 mappings or regulatory datasets have been completed or legally validated.

## Limitations and Assumptions

- HS4 historical extracts are descriptive and are not suitable for CN8-level exposure calculations.
- CN8 product coverage must be reviewed against the applicable legislation.
- Default emissions values are not substitutes for verified installation-level emissions.
- Scenario results depend on documented assumptions.
- Historical counterfactual estimates are not historical certificate liabilities.
- EU aggregate and member-state trade figures must not be added together.
- Aggregate EU trade statistics cannot establish whether an individual importer meets the 50-tonne threshold.
- Origin-country carbon-price deductions require applicable legal evidence and verification.

This project is intended for analytical, educational and research purposes. It is not a substitute for legal, regulatory or customs compliance advice.

## Future Development

Planned development includes:

- Complete annual CN8 nomenclature integration.
- Legal CBAM product-scope validation.
- Full CN8-level Eurostat Comext extraction.
- Verified regulatory defaults and benchmark datasets.
- Expanded production-route analysis.
- Fully populated exposure calculations.
- DuckDB and dbt warehouse integration.
- Interactive Tableau dashboards.
- Additional automated data-quality and reconciliation tests.

## Author

**Atharva Tiwari**

B.Tech – Electrical and Electronics Engineering

Interested in Data Analytics, Data Engineering, International Trade and Sustainable Finance.

GitHub: [atharvatiwarii](https://github.com/atharvatiwarii)

---

*Built as an independent data analytics and research project.*
