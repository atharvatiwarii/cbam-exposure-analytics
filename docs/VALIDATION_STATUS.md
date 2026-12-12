# Validation status — hand-off bundle

Validation performed in the packaging environment on 12 December 2026.

- `python -m pytest -q`: **21 passed** (synthetic unit tests).
- `python -m compileall -q src tests`: passed.
- Ruff was not available in this packaging environment; run `ruff check src tests` in the project Conda environment.
- DuckDB and dbt-duckdb were not available in this packaging environment; DuckDB loader and dbt model execution were not run here. The user previously reported DuckDB 1.5.6 and dbt-duckdb 1.11.1 in the local Conda environment. Run `python src/build_exposure.py`, then `cd dbt_cbam && dbt debug && dbt build` after populating all required source inputs.
- Eurostat CN8 extractor was syntax-checked and has a JSON-stat decoder test, but was not run against the live Comext API during this packaging run.
- Tableau workbook integration is documented but not executed; the user's local `.twbx` workbook was not available to this packaging process.
- The remote GitHub repository was inspected read-only. GitHub write operations returned HTTP 403, so no remote commit or pull request was created.

## Required external data before producing actual exposure results

The CSV files suffixed `_TEMPLATE.csv` are schemas, not populated official datasets. The user must populate and validate: annual CN nomenclature; legal CN8 scope and exclusions; default embedded-emissions values by applicable goods category, origin, production route and effective year; CBAM default benchmarks by goods category/route/effective year; annual CBAM factor/CSCF and default mark-up reference; actual annual CN8 trade observations; and any eligible third-country carbon-price credit evidence. The extractor refuses to run without validated CN8 scope records. The exposure engine refuses to calculate without validated defaults, benchmarks, factors and scenario source references.

## Interpretation limits

Historical 2022–2025 outputs are retrospective exposure proxies/counterfactual screening under the selected regulatory model vintage, not actual historical CBAM liabilities. Aggregate trade does not identify an importing legal entity, producing installation, actual production route, or verified installation-level emissions. An adjusted cost field is only populated when eligible origin-credit inputs have passed the project's verification gate.
