# Data Input Register and Source Checklist

| Input | Official source | Grain | Status in this package |
|---|---|---|---|
| EU imports value/quantity | Eurostat Comext DS-045409 | year x reporter x partner x flow x CN8 x indicator | Existing prior HS7208 aggregate retained as descriptive only; CN8 file required |
| CN nomenclature | Annual EU Combined Nomenclature / TARIC | year x CN8 | template only; official annual file must be supplied |
| CBAM scope | Regulation (EU) 2023/956 Annex I, as amended; current Commission guidance | legal CN entry or prefix x effective version | template + prefix expansion tool; legal review required |
| Default emissions | Regulation (EU) 2025/2621 as corrected by 2026/1740 | category x origin x route x year | template only; no values fabricated |
| CBAM benchmarks | Regulation (EU) 2025/2620 | goods category x route x effective year | template only; no values fabricated |
| CBAM factor / CSCF | EU ETS / CBAM legally applicable year inputs | model year | template only; populate from official source for each model year |
| Certificate prices | Commission published CBAM price series | official period | 2026 Q1-Q3 populated; Q4 pending on 2026-12-12 |
| Origin carbon-price credit | Regulation (EU) 2026/2498 and certified installation evidence | installation x reporting period x goods | template only; must not be inferred at aggregate trade level |
| Emissions actuals | Verified installation operator evidence under CBAM methodology | installation x production route x goods | not available in aggregate public trade data |

## Quality gates
- Trade fact grain must be unique.
- CN codes must be text and eight digits with a nomenclature version.
- Scope join must be many-to-one and validated only.
- EU27 aggregate not combined with country reporters.
- Emissions defaults are unique by category/origin/route/effective year; benchmarks are unique by category/route/effective year.
- All numeric inputs finite and non-negative where applicable.
- No zero imputation for missing quantity.
- Origin credit must carry verified status and a source reference.
