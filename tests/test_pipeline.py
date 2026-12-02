"""Automated QA & reconciliation tests for Food Commodity Market Analysis pipeline."""

from pathlib import Path
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"


def test_clean_prices_schema_and_integrity():
    df = pd.read_csv(PROC / "commodity_prices_clean.csv")
    assert len(df) > 5000
    assert df["commodity"].nunique() == 5
    assert df["date"].isna().sum() == 0
    assert df.duplicated(subset=["date", "commodity"]).sum() == 0
    assert (df["price_usd_mt"] > 0).all()
    assert (df["price_inr_mt"] > 0).all()
    assert (df["price_aud_mt"] > 0).all()
    assert df[["usd_inr", "aud_usd", "usd_brl", "crude_oil_usd_bbl"]].isna().sum().sum() == 0


def test_unit_conversion_accuracy():
    df = pd.read_csv(PROC / "commodity_prices_clean.csv")
    wheat_sample = df[df["commodity"] == "Wheat"].iloc[0]
    expected_usd_mt = round((wheat_sample["raw_close"] / 100.0) * 36.7437, 2)
    assert abs(wheat_sample["price_usd_mt"] - expected_usd_mt) <= 0.02

    sugar_sample = df[df["commodity"] == "Sugar"].iloc[0]
    expected_sugar_mt = round((sugar_sample["raw_close"] / 100.0) * 2204.6226, 2)
    assert abs(sugar_sample["price_usd_mt"] - expected_sugar_mt) <= 0.05


def test_sql_reconciles_with_pandas():
    clean_df = pd.read_csv(PROC / "commodity_prices_clean.csv")
    sql_monthly = pd.read_csv(REPORTS / "sql_monthly_summary.csv")

    # Compare Wheat 2026-10 average across Pandas and SQL report
    pd_val = round(
        clean_df[(clean_df["commodity"] == "Wheat") & (clean_df["year_month"] == "2026-10")]["price_usd_mt"].mean(),
        2,
    )
    sql_val = float(
        sql_monthly[(sql_monthly["commodity_name"] == "Wheat") & (sql_monthly["year_month"] == "2026-10")]["avg_usd_mt"].iloc[0]
    )
    assert abs(pd_val - sql_val) <= 0.01


def test_sqlite_tables_and_workbook_exist():
    with sqlite3.connect(PROC / "commodity_market.db") as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert {"dim_commodities", "dim_fx_macro", "fact_daily_prices", "dim_countries", "fact_production_trade"}.issubset(tables)
    assert (REPORTS / "Food_Commodity_Market_Analysis.xlsx").exists()
