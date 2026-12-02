# Data Quality & Standardization Audit

## 1. Price & Macro Pipeline Checks
- **Raw market records ingested:** `12482` across 10 tickers (5 commodities + 3 FX pairs + 2 macro/freight drivers).
- **Cleaned commodity price rows:** `6176` (`2022-01-03` to `2026-12-02`).
- **Missing Close prices dropped:** `0` | **Non-positive prices dropped:** `0` | **Duplicate `(date, commodity)` dropped:** `0`.
- **Cross-market FX/Macro calendar gaps forward-filled:** `89` cells (caused by differing US commodity vs FX/global trading holidays).
- **Zero-volume contract rollover/settlement rows flagged:** `39` (retained for continuous pricing, noted for liquidity checks).

## 2. Production & Trade Pipeline Checks (World Bank Open Data)
- **Records standardized:** `55` country-year observations (`2018–2025`, 7 key agricultural countries).
- **Publication lag gaps detected (`has_production_gap=1`):** `6` rows (2025 cereal production not yet published in World Bank WDI).
- **Trade reporting gaps detected (`has_trade_gap=1`):** `0` rows.

## 3. Commodity Summary Statistics & Outlier Counts

| commodity | records | start_date | end_date | missing_business_days_holidays | mean_usd_mt | median_usd_mt | std_usd_mt | price_iqr_outliers | return_z_outliers |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Corn | 1235 | 2022-01-03 | 2026-12-02 | 48 | 203.03 | 182.08 | 45.41 | 0 | 16 |
| Live_Cattle | 1234 | 2022-01-03 | 2026-12-01 | 49 | 4181.41 | 4062.57 | 759.19 | 0 | 17 |
| Soybeans | 1235 | 2022-01-03 | 2026-12-02 | 48 | 462.66 | 443.68 | 78.62 | 0 | 13 |
| Sugar | 1237 | 2022-01-03 | 2026-12-02 | 46 | 426.71 | 418.0 | 75.89 | 7 | 15 |
| Wheat | 1235 | 2022-01-03 | 2026-12-02 | 48 | 240.28 | 219.54 | 56.35 | 79 | 14 |