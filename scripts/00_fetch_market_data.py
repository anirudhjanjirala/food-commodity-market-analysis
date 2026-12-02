"""Fetch real historical food commodity futures and FX rates from Yahoo Finance."""

from pathlib import Path
import pandas as pd
import yfinance as yf

TICKERS = {
    "Wheat": "ZW=F",
    "Corn": "ZC=F",
    "Soybeans": "ZS=F",
    "Sugar": "SB=F",
    "Live_Cattle": "LE=F",
    "USD_INR": "INR=X",
    "AUD_USD": "AUDUSD=X",
}


def main() -> None:
    out_dir = Path(__file__).resolve().parents[1] / "data" / "raw"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "yahoo_commodities_raw.csv"

    frames = []
    for name, sym in TICKERS.items():
        df = yf.download(sym, start="2022-01-01", progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df.reset_index()
        df["Commodity"] = name
        df["Ticker"] = sym
        frames.append(df[["Date", "Commodity", "Ticker", "Open", "High", "Low", "Close", "Volume"]])

    raw_df = pd.concat(frames, ignore_index=True)
    raw_df.to_csv(out_path, index=False)
    print(f"Saved {len(raw_df)} rows to {out_path}")


if __name__ == "__main__":
    main()
