# Food Commodity Market Analysis

End-to-end agricultural commodity market engineering, SQL analytics with FX attribution, automated data-quality testing (`pytest`), Excel executive dashboards, and primary-source-verified market reporting.

## Project Objective
1. **Standardize multi-source datasets:** Combine CBOT/ICE/CME commodity futures (`Wheat`, `Corn`, `Soybeans`, `Sugar`, `Live Cattle`), FX pairs (`USD/INR`, `AUD/USD`, `USD/BRL`), freight/energy proxy (`WTI Crude Oil`, `DXY`), and **World Bank Open Data** production & food trade indicators (`USA`, `AUS`, `BRA`, `IND`, `UKR`, `ARG`, `CHN`).
2. **Audit data quality:** Standardize dates (`YYYY-MM-DD`), convert mixed units (`cents/bushel`, `cents/lb`) to `USD/MT`, `INR/MT`, `AUD/MT`, and `BRL/MT`, log cross-market holiday gaps, and flag IQR + Z-score (`|z| > 3`) outliers.
3. **Run SQL analytics:** Execute multi-table SQL queries (`JOIN`, `GROUP BY`, `HAVING`, `CASE WHEN`, `LAG()`, `RANK()`) including **Quarterly FX Impact Attribution** (separating commodity USD moves from local INR currency moves).
4. **Build Excel dashboards & verified market notes:** Deliver a 7-sheet Excel workbook with dynamic formulas, conditional formatting, and charts, paired with an **AI Research Verification Log** cross-checked against **November 2026 USDA WASDE** and **Meat & Livestock Australia (MLA)** reports.

## Repository Structure
```text
food-commodity-market-analysis/
├── data/
│   ├── raw/                  # Raw futures, FX/macro & World Bank production/trade CSVs
│   └── processed/            # Standardized CSVs, QA audit & 5-table SQLite database
├── sql/
│   └── commodity_aggregations.sql   # 5 analytical queries (Monthly, FX Attribution, Regimes, Shocks, Trade)
├── scripts/
│   ├── 00_fetch_market_data.py      # Reproducible yfinance + World Bank API ingestion
│   ├── 01_clean_and_standardize.py  # Unit/FX standardization, rolling vol & QA audit
│   ├── 02_run_sql_aggregations.py   # Runs SQL suite & exports CSVs
│   └── 03_build_excel_report.py     # Builds 7-sheet Excel workbook & PNG charts
├── tests/
│   └── test_pipeline.py             # pytest QA & SQL-vs-Pandas reconciliation tests
├── reports/
│   ├── Food_Commodity_Market_Analysis.xlsx  # Live Excel workbook + charts
│   ├── Data_Quality_Audit.md                # Full ingestion, gap & outlier audit
│   ├── Weekly_Market_Note.md                # CFCO-style sourcing & FX brief
│   ├── commodity_trends.png                 # Prices + WTI Crude freight proxy chart
│   ├── production_trade_overview.png        # Global cereal output & net food trade chart
│   └── sql_*.csv                            # All 5 SQL query exports
└── docs/
    └── AI_Research_Verification_Log.md      # Quantitative USDA WASDE & MLA audit
```

![Commodity Price Trends](reports/commodity_trends.png)
![Production and Trade Overview](reports/production_trade_overview.png)

## Reproduce & Test
```bash
pip install -r requirements.txt
python scripts/00_fetch_market_data.py
python scripts/01_clean_and_standardize.py
python scripts/02_run_sql_aggregations.py
python scripts/03_build_excel_report.py
python -m pytest -v
```
