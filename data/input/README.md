# Trade input

`trade_cn8_annual.csv` is produced by `src/extract_comext_cn8.py` after the annual CN nomenclature and legal CBAM product mapping are prepared and reviewed. The `trade_cn8_annual_TEMPLATE.csv` defines the required schema.

Keep product codes as eight-digit strings and retain `cn_version_year`. Retrieve member-state reporters separately from the `EU27_2020` aggregate. Never add aggregate and member-state observations together. Preserve raw Comext responses under `data/raw/comext_cn8/`.

The pipeline quarantines records with missing quantities, positive trade value and zero physical quantity, invalid CN8 identifiers or missing classification vintage. Quarantined records are kept in a published exclusions file for data-quality review.
