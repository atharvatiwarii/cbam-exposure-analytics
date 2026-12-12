# User Manual - quick operating reference

1. Install dependencies and `pip install -e .`.
2. Obtain annual CN nomenclature and CBAM Annex scope source files.
3. Run `python src/build_cn8_scope.py --year YYYY`; review all pending rows and validate only after checking legal coverage.
4. Extract Comext CN8 values and quantities for EU member-state reporters, India partner, imports, 2022-2025. Keep source observation/status metadata and correct units.
5. Populate emissions defaults, CBAM benchmarks, CBAM factor/CSCF, scenario, price and (if available) certified origin price credit inputs. Keep regulation/table/source/effective-year fields.
6. Run `pytest -q` and `ruff check src tests`.
7. Run `python src/build_exposure.py`.
8. Copy the generated DuckDB marts to dbt profile, run `dbt debug` and `dbt build`.
9. Connect Tableau to the published exposure CSV or DuckDB marts.
10. Review `adjusted_cbam_cost_estimate_eur`: it must remain NULL unless a verified carbon-price-credit record has been supplied.

## Common errors
- No validated CN8 mapping: review the official nomenclature and Annex scope. Do not loosen the status filter.
- No matching emissions default: check goods category, India origin, route and model-year effective dates.
- Missing benchmark: check goods category, route, effective year and Annex table.
- Missing factors: populate CBAM factor and CSCF for model year.
- Empty adjusted cost: expected without verified origin carbon-price credit evidence.
- Duplicate join: check the defined grain in reference files; never drop duplicates blindly.
