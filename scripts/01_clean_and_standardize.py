"""Clean, standardize, QA-check, and load price, macro/FX, and World Bank production/trade data."""

from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd

COMMODITY_META = {
    "Wheat": {"category": "Grains", "raw_unit": "US cents/bushel", "units_per_mt": 36.7437, "source": "CBOT (ZW=F)"},
    "Corn": {"category": "Grains", "raw_unit": "US cents/bushel", "units_per_mt": 39.3680, "source": "CBOT (ZC=F)"},
    "Soybeans": {"category": "Oilseeds", "raw_unit": "US cents/bushel", "units_per_mt": 36.7437, "source": "CBOT (ZS=F)"},
    "Sugar": {"category": "Softs", "raw_unit": "US cents/lb", "units_per_mt": 2204.6226, "source": "ICE (SB=F)"},
    "Live_Cattle": {"category": "Livestock", "raw_unit": "US cents/lb", "units_per_mt": 2204.6226, "source": "CME (LE=F)"},
}

COUNTRY_ROLES = {
    "USA": "Major Exporter (Grains/Oilseeds/Beef)",
    "AUS": "Major Exporter (Wheat/Beef)",
    "BRA": "Major Exporter (Soybeans/Corn/Sugar/Beef)",
    "ARG": "Major Exporter (Soybeans/Corn/Wheat)",
    "UKR": "Major Exporter (Wheat/Corn)",
    "IND": "Major Producer & Exporter (Sugar/Rice) / Importer (Veg Oils)",
    "CHN": "Major Importer (Soybeans/Beef/Grains)",
}


def build_fx_macro_table(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Pivot FX and macro/freight proxy series onto a complete business-day calendar."""
    fx_raw = raw_df[raw_df["Commodity"].isin(["USD_INR", "AUD_USD", "USD_BRL", "Crude_Oil", "DXY"])].copy()
    fx_raw["date"] = pd.to_datetime(fx_raw["Date"]).dt.strftime("%Y-%m-%d")
    piv = fx_raw.pivot_table(index="date", columns="Commodity", values="Close", aggfunc="last").sort_index()
    missing_before_ffill = int(piv.isna().sum().sum())
    piv = piv.ffill().bfill().reset_index()
    piv.columns.name = None
    piv = piv.rename(
        columns={
            "USD_INR": "usd_inr",
            "AUD_USD": "aud_usd",
            "USD_BRL": "usd_brl",
            "Crude_Oil": "crude_oil_usd_bbl",
            "DXY": "dxy_index",
        }
    )
    return piv, missing_before_ffill


def flag_outliers_and_rolling(group: pd.DataFrame) -> pd.DataFrame:
    """Compute rolling stats, daily returns, and IQR + Z-score outlier flags."""
    g = group.sort_values("date").copy()
    g["daily_return_pct"] = g["price_usd_mt"].pct_change() * 100.0
    g["roll_mean_30d"] = g["price_usd_mt"].rolling(30, min_periods=5).mean().round(2)
    g["roll_vol_30d_ann_pct"] = (g["daily_return_pct"].rolling(30, min_periods=10).std() * np.sqrt(252)).round(2)

    q1 = g["price_usd_mt"].quantile(0.25)
    q3 = g["price_usd_mt"].quantile(0.75)
    iqr = q3 - q1
    g["is_price_iqr_outlier"] = (
        (g["price_usd_mt"] < q1 - 1.5 * iqr) | (g["price_usd_mt"] > q3 + 1.5 * iqr)
    ).astype(int)

    ret = g["daily_return_pct"].fillna(0.0)
    ret_std = ret.std(ddof=0)
    z_scores = (ret - ret.mean()) / ret_std if ret_std > 0 else pd.Series(0.0, index=g.index)
    g["return_zscore"] = z_scores.round(3)
    g["is_return_z_outlier"] = (z_scores.abs() > 3.0).astype(int)
    return g


def clean_production_trade(wb_path: Path) -> pd.DataFrame:
    """Standardize World Bank annual production and food trade indicators into wide table."""
    wb = pd.read_csv(wb_path)
    piv = wb.pivot_table(
        index=["country_iso3", "country_name", "year"],
        columns="metric_name",
        values="value",
        aggfunc="first",
    ).reset_index()
    piv.columns.name = None
    piv["cereal_production_mmt"] = (piv["cereal_production_mt"] / 1_000_000.0).round(2)
    piv["net_food_trade_balance_pp"] = (
        piv["food_exports_pct_merchandise"] - piv["food_imports_pct_merchandise"]
    ).round(2)
    piv["has_production_gap"] = piv["cereal_production_mt"].isna().astype(int)
    piv["has_trade_gap"] = (
        piv["food_exports_pct_merchandise"].isna() | piv["food_imports_pct_merchandise"].isna()
    ).astype(int)
    return piv.sort_values(["country_iso3", "year"]).reset_index(drop=True)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    raw_dir = root / "data" / "raw"
    proc_dir = root / "data" / "processed"
    reports_dir = root / "reports"
    proc_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    raw_df = pd.read_csv(raw_dir / "yahoo_commodities_raw.csv")
    fx_macro_df, fx_gaps_filled = build_fx_macro_table(raw_df)

    comm_df = raw_df[raw_df["Commodity"].isin(COMMODITY_META.keys())].copy()
    comm_df["date"] = pd.to_datetime(comm_df["Date"], errors="coerce").dt.strftime("%Y-%m-%d")

    missing_close = int(comm_df["Close"].isna().sum())
    non_positive = int((comm_df["Close"] <= 0).sum())
    dup_count = int(comm_df.duplicated(subset=["date", "Commodity"]).sum())
    zero_vol_count = int((comm_df["Volume"].fillna(0) == 0).sum())

    comm_df = comm_df.dropna(subset=["date", "Close"])
    comm_df = comm_df[comm_df["Close"] > 0]
    comm_df = comm_df.drop_duplicates(subset=["date", "Commodity"], keep="last")

    # Standardize units -> USD/MT
    comm_df["raw_unit"] = comm_df["Commodity"].map(lambda c: COMMODITY_META[c]["raw_unit"])
    comm_df["units_per_mt"] = comm_df["Commodity"].map(lambda c: COMMODITY_META[c]["units_per_mt"])
    comm_df["price_usd_mt"] = ((comm_df["Close"] / 100.0) * comm_df["units_per_mt"]).round(2)

    # Merge FX & macro drivers
    merged = comm_df.merge(fx_macro_df, on="date", how="left")
    fx_cols = ["usd_inr", "aud_usd", "usd_brl", "crude_oil_usd_bbl", "dxy_index"]
    merged[fx_cols] = merged[fx_cols].ffill().bfill()

    merged["price_inr_mt"] = (merged["price_usd_mt"] * merged["usd_inr"]).round(2)
    merged["price_aud_mt"] = (merged["price_usd_mt"] / merged["aud_usd"]).round(2)
    merged["price_brl_mt"] = (merged["price_usd_mt"] * merged["usd_brl"]).round(2)

    dt = pd.to_datetime(merged["date"])
    merged["year"] = dt.dt.year
    merged["month"] = dt.dt.month
    merged["year_month"] = dt.dt.strftime("%Y-%m")
    merged["quarter"] = dt.dt.to_period("Q").astype(str)

    cleaned_parts = [flag_outliers_and_rolling(grp) for _, grp in merged.groupby("Commodity", sort=True)]
    cleaned = pd.concat(cleaned_parts, ignore_index=True)
    cleaned = cleaned.rename(
        columns={"Commodity": "commodity", "Ticker": "ticker", "Close": "raw_close", "Volume": "volume"}
    )
    cleaned["daily_return_pct"] = cleaned["daily_return_pct"].round(3)

    cols = [
        "date", "year", "month", "year_month", "quarter",
        "commodity", "ticker", "raw_unit", "raw_close", "volume",
        "price_usd_mt", "price_inr_mt", "price_aud_mt", "price_brl_mt",
        "usd_inr", "aud_usd", "usd_brl", "crude_oil_usd_bbl", "dxy_index",
        "roll_mean_30d", "roll_vol_30d_ann_pct",
        "daily_return_pct", "return_zscore", "is_price_iqr_outlier", "is_return_z_outlier",
    ]
    cleaned = cleaned[cols].sort_values(["commodity", "date"]).reset_index(drop=True)
    cleaned.to_csv(proc_dir / "commodity_prices_clean.csv", index=False)

    # Clean World Bank production & trade data
    prod_trade_df = clean_production_trade(raw_dir / "worldbank_production_trade_raw.csv")
    prod_trade_df.to_csv(proc_dir / "production_trade_clean.csv", index=False)

    # QA audit CSV
    qa_rows = []
    all_weekdays = pd.bdate_range(cleaned["date"].min(), cleaned["date"].max()).strftime("%Y-%m-%d")
    for comm, grp in cleaned.groupby("commodity"):
        missing_bdays = len(set(all_weekdays) - set(grp["date"]))
        qa_rows.append(
            {
                "commodity": comm,
                "records": len(grp),
                "start_date": grp["date"].min(),
                "end_date": grp["date"].max(),
                "missing_business_days_holidays": missing_bdays,
                "mean_usd_mt": round(float(np.mean(grp["price_usd_mt"])), 2),
                "median_usd_mt": round(float(np.median(grp["price_usd_mt"])), 2),
                "std_usd_mt": round(float(np.std(grp["price_usd_mt"], ddof=1)), 2),
                "price_iqr_outliers": int(grp["is_price_iqr_outlier"].sum()),
                "return_z_outliers": int(grp["is_return_z_outlier"].sum()),
            }
        )
    qa_df = pd.DataFrame(qa_rows)
    qa_df.to_csv(proc_dir / "data_quality_audit.csv", index=False)

    # Markdown QA Audit Report
    audit_md = [
        "# Data Quality & Standardization Audit",
        "",
        "## 1. Price & Macro Pipeline Checks",
        f"- **Raw market records ingested:** `{len(raw_df)}` across 10 tickers (5 commodities + 3 FX pairs + 2 macro/freight drivers).",
        f"- **Cleaned commodity price rows:** `{len(cleaned)}` (`{cleaned['date'].min()}` to `{cleaned['date'].max()}`).",
        f"- **Missing Close prices dropped:** `{missing_close}` | **Non-positive prices dropped:** `{non_positive}` | **Duplicate `(date, commodity)` dropped:** `{dup_count}`.",
        f"- **Cross-market FX/Macro calendar gaps forward-filled:** `{fx_gaps_filled}` cells (caused by differing US commodity vs FX/global trading holidays).",
        f"- **Zero-volume contract rollover/settlement rows flagged:** `{zero_vol_count}` (retained for continuous pricing, noted for liquidity checks).",
        "",
        "## 2. Production & Trade Pipeline Checks (World Bank Open Data)",
        f"- **Records standardized:** `{len(prod_trade_df)}` country-year observations (`2018–2025`, 7 key agricultural countries).",
        f"- **Publication lag gaps detected (`has_production_gap=1`):** `{int(prod_trade_df['has_production_gap'].sum())}` rows (2025 cereal production not yet published in World Bank WDI).",
        f"- **Trade reporting gaps detected (`has_trade_gap=1`):** `{int(prod_trade_df['has_trade_gap'].sum())}` rows.",
        "",
        "## 3. Commodity Summary Statistics & Outlier Counts",
        "",
        "| " + " | ".join(qa_df.columns) + " |",
        "| " + " | ".join(["---"] * len(qa_df.columns)) + " |",
        *[
            "| " + " | ".join(str(v) for v in row) + " |"
            for row in qa_df.itertuples(index=False, name=None)
        ],
    ]
    (reports_dir / "Data_Quality_Audit.md").write_text("\n".join(audit_md), encoding="utf-8")

    # Normalized SQLite Database
    db_path = proc_dir / "commodity_market.db"
    if db_path.exists():
        db_path.unlink()

    dim_commodities = pd.DataFrame(
        [
            {
                "commodity_id": idx + 1,
                "commodity_name": name,
                "category": meta["category"],
                "raw_unit": meta["raw_unit"],
                "source_exchange": meta["source"],
            }
            for idx, (name, meta) in enumerate(COMMODITY_META.items())
        ]
    )
    id_map = dict(zip(dim_commodities["commodity_name"], dim_commodities["commodity_id"]))

    fact_prices = cleaned[
        [
            "date", "year", "month", "year_month", "quarter",
            "raw_close", "volume", "price_usd_mt", "price_inr_mt", "price_aud_mt", "price_brl_mt",
            "roll_mean_30d", "roll_vol_30d_ann_pct",
            "daily_return_pct", "return_zscore", "is_price_iqr_outlier", "is_return_z_outlier",
        ]
    ].copy()
    fact_prices.insert(1, "commodity_id", cleaned["commodity"].map(id_map))

    dim_countries = (
        prod_trade_df[["country_iso3", "country_name"]]
        .drop_duplicates()
        .assign(market_role=lambda d: d["country_iso3"].map(COUNTRY_ROLES))
        .reset_index(drop=True)
    )

    with sqlite3.connect(db_path) as conn:
        dim_commodities.to_sql("dim_commodities", conn, index=False, if_exists="replace")
        fx_macro_df.to_sql("dim_fx_macro", conn, index=False, if_exists="replace")
        fact_prices.to_sql("fact_daily_prices", conn, index=False, if_exists="replace")
        dim_countries.to_sql("dim_countries", conn, index=False, if_exists="replace")
        prod_trade_df.drop(columns=["country_name"]).to_sql("fact_production_trade", conn, index=False, if_exists="replace")

    print(f"Cleaned {len(cleaned)} price rows and {len(prod_trade_df)} production/trade rows -> {db_path.name}")


if __name__ == "__main__":
    main()
