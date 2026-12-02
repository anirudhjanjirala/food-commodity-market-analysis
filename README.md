# Food Commodity Market Analysis

End-to-end commodity market data engineering, SQL aggregation, Excel reporting, and AI-verified market intelligence built for food supply-chain decision-making.

## Project Objective
Transform raw multi-source agricultural futures and FX data into standardized, QA-checked insights (`USD/MT`, `INR/MT`, `AUD/MT`), combine SQL monthly/quarterly aggregations with Excel dashboards, and pair quantitative trends with verified USDA and Meat & Livestock Australia (MLA) market research.

## Repository Structure
```text
food-commodity-market-analysis/
├── data/
│   ├── raw/                  # Raw downloaded futures & FX data (2022–2026)
│   └── processed/            # Cleaned CSVs, QA audit log, and SQLite database
├── sql/
│   └── commodity_aggregations.sql   # JOIN, GROUP BY, HAVING, CASE, and LAG() queries
├── scripts/
│   ├── 00_fetch_market_data.py      # Reproducible data download via yfinance
│   ├── 01_clean_and_standardize.py  # Unit/FX standardization, QA & outlier detection
│   ├── 02_run_sql_aggregations.py   # Runs SQL queries & exports CSV summaries
│   └── 03_build_excel_report.py     # Builds Excel workbook with formulas & charts
├── reports/
│   ├── Food_Commodity_Market_Analysis.xlsx  # Multi-sheet workbook + Excel charts
│   ├── Weekly_Market_Note.md                # Sourcing desk weekly market note
│   ├── commodity_trends.png                 # Trend visualization
│   └── sql_*.csv                            # Monthly, quarterly & outlier SQL outputs
└── docs/
    └── AI_Research_Verification_Log.md      # AI claim vs. primary source audit
```

## Key Data Engineering & Analysis Steps
1. **Standardization:** Converted mixed commodity units (`US cents/bushel` for Wheat/Corn/Soybeans; `US cents/lb` for Sugar/Live Cattle) into `USD/MT`, then merged daily `USD/INR` and `AUD/USD` FX rates (forward-filling market holidays) to compute `INR/MT` and `AUD/MT`.
2. **Data Quality & Outlier Checks:** Validated missing values, non-positive prices, and duplicates; flagged price-level outliers via **IQR (`1.5 * IQR`)** and daily return spikes via **Z-score (`|z| > 3`)**.
3. **SQL Analytics (`sqlite3`):** Normalized schema (`dim_commodities`, `dim_fx_rates`, `fact_daily_prices`) queried with `INNER JOIN`, `LEFT JOIN`, `GROUP BY`, `HAVING`, `CASE WHEN`, and `LAG()` window functions for MoM and QoQ % changes.
4. **Excel Reporting:** Generated `Food_Commodity_Market_Analysis.xlsx` with live dynamic formulas (`COUNTIF`, `AVERAGEIF`, `MAXIFS`, `MINIFS`, `IFERROR`), a pivot-ready monthly matrix, and embedded Line/Bar charts.
5. **AI Research Verification:** Logged AI-assisted summaries alongside primary USDA WASDE and MLA reports, verifying claims and flagging tariff/quota nuances and data limitations.

![Commodity Price Trends](reports/commodity_trends.png)

## How to Reproduce
```bash
pip install -r requirements.txt
python scripts/00_fetch_market_data.py
python scripts/01_clean_and_standardize.py
python scripts/02_run_sql_aggregations.py
python scripts/03_build_excel_report.py
```
