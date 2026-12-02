"""Fetch real food commodity futures, macro/freight/FX drivers, and World Bank production & trade datasets."""

from pathlib import Path
import pandas as pd
import requests
import yfinance as yf

MARKET_TICKERS = {
    "Wheat": "ZW=F",
    "Corn": "ZC=F",
    "Soybeans": "ZS=F",
    "Sugar": "SB=F",
    "Live_Cattle": "LE=F",
    "USD_INR": "INR=X",
    "AUD_USD": "AUDUSD=X",
    "USD_BRL": "BRL=X",
    "Crude_Oil": "CL=F",
    "DXY": "DX-Y.NYB",
}

WB_INDICATORS = {
    "AG.PRD.CREL.MT": "cereal_production_mt",
    "AG.YLD.CREL.KG": "cereal_yield_kg_per_ha",
    "TX.VAL.FOOD.ZS.UN": "food_exports_pct_merchandise",
    "TM.VAL.FOOD.ZS.UN": "food_imports_pct_merchandise",
}
WB_COUNTRIES = "USA;AUS;BRA;IND;UKR;ARG;CHN"


def fetch_market_data(out_path: Path) -> pd.DataFrame:
    frames = []
    for name, sym in MARKET_TICKERS.items():
        df = yf.download(sym, start="2022-01-01", progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df.reset_index()
        df["Commodity"] = name
        df["Ticker"] = sym
        frames.append(df[["Date", "Commodity", "Ticker", "Open", "High", "Low", "Close", "Volume"]])

    raw_df = pd.concat(frames, ignore_index=True)
    raw_df.to_csv(out_path, index=False)
    return raw_df


def fetch_worldbank_data(out_path: Path) -> pd.DataFrame:
    rows = []
    session = requests.Session()
    for ind_code, ind_name in WB_INDICATORS.items():
        url = (
            f"https://api.worldbank.org/v2/country/{WB_COUNTRIES}/indicator/{ind_code}"
            "?format=json&date=2018:2025&per_page=500"
        )
        payload = None
        for attempt in range(3):
            try:
                resp = session.get(url, timeout=40)
                resp.raise_for_status()
                payload = resp.json()
                break
            except requests.RequestException as exc:
                print(f"World Bank retry {attempt + 1}/3 for {ind_code}: {exc}")
        if not payload or len(payload) < 2 or not payload[1]:
            continue
        for item in payload[1]:
            if item["value"] is None:
                continue
            rows.append(
                {
                    "country_iso3": item["countryiso3code"],
                    "country_name": item["country"]["value"],
                    "year": int(item["date"]),
                    "indicator_code": ind_code,
                    "metric_name": ind_name,
                    "value": round(float(item["value"]), 4),
                    "source": "World Bank Open Data API",
                }
            )
    wb_df = pd.DataFrame(rows).sort_values(["country_iso3", "metric_name", "year"]).reset_index(drop=True)
    wb_df.to_csv(out_path, index=False)
    return wb_df


def main() -> None:
    raw_dir = Path(__file__).resolve().parents[1] / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    market_df = fetch_market_data(raw_dir / "yahoo_commodities_raw.csv")
    wb_df = fetch_worldbank_data(raw_dir / "worldbank_production_trade_raw.csv")
    print(f"Saved market rows={len(market_df)} and World Bank production/trade rows={len(wb_df)}")


if __name__ == "__main__":
    main()
