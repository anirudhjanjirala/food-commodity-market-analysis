"""Clean, standardize, QA-check, and load food commodity data into CSV and SQLite."""

from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd

# Conversion factors to Metric Tons (MT)
# CBOT grains (Wheat, Corn, Soybeans) trade in US cents per bushel;
# ICE Sugar #11 and CME Live Cattle trade in US cents per pound.
COMMODITY_META = {
    "Wheat": {"category": "Grains", "raw_unit": "US cents/bushel", "units_per_mt": 36.7437, "source": "CBOT (ZW=F)"},
    "Corn": {"category": "Grains", "raw_unit": "US cents/bushel", "units_per_mt": 39.3680, "source": "CBOT (ZC=F)"},
    "Soybeans": {"category": "Oilseeds", "raw_unit": "US cents/bushel", "units_per_mt": 36.7437, "source": "CBOT (ZS=F)"},
    "Sugar": {"category": "Softs", "raw_unit": "US cents/lb", "units_per_mt": 2204.6226, "source": "ICE (SB=F)"},
    "Live_Cattle": {"category": "Livestock", "raw_unit": "US cents/lb", "units_per_mt": 2204.6226, "source": "CME (LE=F)"},
}


def build_fx_table(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Pivot FX rates and forward-fill holiday gaps."""
    fx_raw = raw_df[raw_df["Commodity"].isin(["USD_INR", "AUD_USD"])].copy()
    fx_raw["date"] = pd.to_datetime(fx_raw["Date"]).dt.strftime("%Y-%m-%d")
    fx_pivot = fx_raw.pivot_table(index="date", columns="Commodity", values="Close", aggfunc="last")
    fx_pivot = fx_pivot.sort_index().ffill().bfill().reset_index()
    fx_pivot.columns.name = None
    return fx_pivot.rename(columns={"USD_INR": "usd_inr", "AUD_USD": "aud_usd"})


def flag_outliers(group: pd.DataFrame) -> pd.DataFrame:
    """Flag price and daily-return outliers using IQR and Z-score."""
    g = group.sort_values("date").copy()
    g["daily_return_pct"] = g["price_usd_mt"].pct_change() * 100.0

    # Price-level IQR bounds
    q1 = g["price_usd_mt"].quantile(0.25)
    q3 = g["price_usd_mt"].quantile(0.75)
    iqr = q3 - q1
    lower_iqr = q1 - 1.5 * iqr
    upper_iqr = q3 + 1.5 * iqr
    g["is_price_iqr_outlier"] = ((g["price_usd_mt"] < lower_iqr) | (g["price_usd_mt"] > upper_iqr)).astype(int)

    # Return Z-score (> 3 std dev from mean daily return)
    ret = g["daily_return_pct"].fillna(0.0)
    ret_std = ret.std(ddof=0)
    z_scores = (ret - ret.mean()) / ret_std if ret_std > 0 else pd.Series(0.0, index=g.index)
    g["return_zscore"] = z_scores.round(3)
    g["is_return_z_outlier"] = (z_scores.abs() > 3.0).astype(int)
    return g


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    raw_path = root / "data" / "raw" / "yahoo_commodities_raw.csv"
    proc_dir = root / "data" / "processed"
    proc_dir.mkdir(parents=True, exist_ok=True)

    raw_df = pd.read_csv(raw_path)
    initial_rows = len(raw_df)

    # Build FX table first
    fx_df = build_fx_table(raw_df)

    # Filter commodities
    comm_df = raw_df[raw_df["Commodity"].isin(COMMODITY_META.keys())].copy()
    comm_df["date"] = pd.to_datetime(comm_df["Date"], errors="coerce").dt.strftime("%Y-%m-%d")

    # QA checks: missing prices, non-positive values, duplicates
    missing_close = int(comm_df["Close"].isna().sum())
    non_positive = int((comm_df["Close"] <= 0).sum())
    dup_count = int(comm_df.duplicated(subset=["date", "Commodity"]).sum())

    comm_df = comm_df.dropna(subset=["date", "Close"])
    comm_df = comm_df[comm_df["Close"] > 0]
    comm_df = comm_df.drop_duplicates(subset=["date", "Commodity"], keep="last")

    # Unit standardization: US cents/unit -> USD/MT
    comm_df["raw_unit"] = comm_df["Commodity"].map(lambda c: COMMODITY_META[c]["raw_unit"])
    comm_df["units_per_mt"] = comm_df["Commodity"].map(lambda c: COMMODITY_META[c]["units_per_mt"])
    comm_df["price_usd_mt"] = ((comm_df["Close"] / 100.0) * comm_df["units_per_mt"]).round(2)

    # Merge FX rates and standardize currencies
    merged = comm_df.merge(fx_df, on="date", how="left")
    merged[["usd_inr", "aud_usd"]] = merged[["usd_inr", "aud_usd"]].ffill().bfill()
    merged["price_inr_mt"] = (merged["price_usd_mt"] * merged["usd_inr"]).round(2)
    merged["price_aud_mt"] = (merged["price_usd_mt"] / merged["aud_usd"]).round(2)

    # Time attributes
    dt = pd.to_datetime(merged["date"])
    merged["year"] = dt.dt.year
    merged["month"] = dt.dt.month
    merged["year_month"] = dt.dt.strftime("%Y-%m")
    merged["quarter"] = dt.dt.to_period("Q").astype(str)

    # Outlier detection per commodity
    cleaned_parts = [flag_outliers(grp) for _, grp in merged.groupby("Commodity", sort=True)]
    cleaned = pd.concat(cleaned_parts, ignore_index=True)

    cleaned = cleaned.rename(
        columns={
            "Commodity": "commodity",
            "Ticker": "ticker",
            "Close": "raw_close",
            "Volume": "volume",
        }
    )

    cols = [
        "date", "year", "month", "year_month", "quarter",
        "commodity", "ticker", "raw_unit", "raw_close", "volume",
        "price_usd_mt", "price_inr_mt", "price_aud_mt",
        "usd_inr", "aud_usd", "daily_return_pct",
        "return_zscore", "is_price_iqr_outlier", "is_return_z_outlier",
    ]
    cleaned = cleaned[cols].sort_values(["commodity", "date"]).reset_index(drop=True)
    cleaned["daily_return_pct"] = cleaned["daily_return_pct"].round(3)

    clean_csv = proc_dir / "commodity_prices_clean.csv"
    cleaned.to_csv(clean_csv, index=False)

    # Data quality audit summary
    qa_rows = []
    for comm, grp in cleaned.groupby("commodity"):
        qa_rows.append(
            {
                "commodity": comm,
                "records": len(grp),
                "start_date": grp["date"].min(),
                "end_date": grp["date"].max(),
                "mean_usd_mt": round(float(np.mean(grp["price_usd_mt"])), 2),
                "median_usd_mt": round(float(np.median(grp["price_usd_mt"])), 2),
                "std_usd_mt": round(float(np.std(grp["price_usd_mt"], ddof=1)), 2),
                "price_iqr_outliers": int(grp["is_price_iqr_outlier"].sum()),
                "return_z_outliers": int(grp["is_return_z_outlier"].sum()),
            }
        )
    qa_df = pd.DataFrame(qa_rows)
    qa_df.to_csv(proc_dir / "data_quality_audit.csv", index=False)

    # Save normalized SQLite database for SQL aggregations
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
            "raw_close", "volume", "price_usd_mt", "price_inr_mt", "price_aud_mt",
            "daily_return_pct", "return_zscore", "is_price_iqr_outlier", "is_return_z_outlier",
        ]
    ].copy()
    fact_prices.insert(1, "commodity_id", cleaned["commodity"].map(id_map))

    with sqlite3.connect(db_path) as conn:
        dim_commodities.to_sql("dim_commodities", conn, index=False, if_exists="replace")
        fx_df.to_sql("dim_fx_rates", conn, index=False, if_exists="replace")
        fact_prices.to_sql("fact_daily_prices", conn, index=False, if_exists="replace")

    print(
        f"Cleaning complete | raw={initial_rows} | clean={len(cleaned)} | "
        f"missing_dropped={missing_close} | non_pos_dropped={non_positive} | dups_dropped={dup_count}"
    )


if __name__ == "__main__":
    main()
