"""Build multi-sheet Excel reporting workbook with live formulas, FX attribution, production/trade, and charts."""

from pathlib import Path
import matplotlib.pyplot as plt
import openpyxl
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import pandas as pd


def style_header(ws, row_idx: int, num_cols: int) -> None:
    fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    font = Font(color="FFFFFF", bold=True, size=11)
    for col in range(1, num_cols + 1):
        cell = ws.cell(row=row_idx, column=col)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def auto_fit_columns(ws, max_width: int = 26) -> None:
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val = str(cell.value or "")
            if not val.startswith("="):
                max_len = max(max_len, len(val))
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, 12), max_width)


def write_df_sheet(wb: openpyxl.Workbook, title: str, df: pd.DataFrame) -> openpyxl.worksheet.worksheet.Worksheet:
    ws = wb.create_sheet(title=title)
    ws.append(list(df.columns))
    style_header(ws, 1, len(df.columns))
    for row in df.itertuples(index=False, name=None):
        ws.append(list(row))
    ws.freeze_panes = "A2"
    auto_fit_columns(ws)
    return ws


def add_pos_neg_conditional_formatting(ws, col_letter: str, start_row: int, end_row: int) -> None:
    green_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
    green_font = Font(color="274E13")
    red_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
    red_font = Font(color="9C0006")
    cell_range = f"{col_letter}{start_row}:{col_letter}{end_row}"
    ws.conditional_formatting.add(cell_range, CellIsRule(operator="greaterThan", formula=["0"], fill=green_fill, font=green_font))
    ws.conditional_formatting.add(cell_range, CellIsRule(operator="lessThan", formula=["0"], fill=red_fill, font=red_font))


def build_charts_png(monthly_df: pd.DataFrame, prod_trade_df: pd.DataFrame, reports_dir: Path) -> None:
    # 1. Commodity trends + Crude Oil freight proxy
    fig, axes = plt.subplots(2, 1, figsize=(11.5, 8.0), dpi=150)

    sub1 = monthly_df[monthly_df["commodity_name"].isin(["Wheat", "Corn", "Soybeans", "Sugar"])].copy()
    piv1 = sub1.pivot(index="year_month", columns="commodity_name", values="avg_usd_mt")
    piv1.plot(ax=axes[0], linewidth=2)
    axes[0].set_title("Monthly Average Food Commodity Prices (USD / Metric Ton)", fontsize=12, fontweight="bold")
    axes[0].set_ylabel("USD / MT")
    axes[0].set_xlabel("")
    axes[0].grid(alpha=0.3)
    axes[0].legend(loc="upper right", ncol=4, fontsize=9)

    sub2 = monthly_df[monthly_df["commodity_name"] == "Live_Cattle"].set_index("year_month")
    ax2 = axes[1]
    l1 = ax2.plot(sub2.index, sub2["avg_usd_mt"], color="#8B0000", linewidth=2, label="Live Cattle (USD/MT)")
    ax2.set_ylabel("Live Cattle (USD / MT)", color="#8B0000")
    ax2_r = ax2.twinx()
    l2 = ax2_r.plot(sub2.index, sub2["avg_crude_usd_bbl"], color="#1f77b4", linestyle="--", linewidth=1.6, label="WTI Crude Oil (USD/bbl, Freight Proxy)")
    ax2_r.set_ylabel("WTI Crude (USD / bbl)", color="#1f77b4")
    ax2.set_title("Live Cattle Price vs. WTI Crude Oil (Freight & Input Cost Proxy)", fontsize=12, fontweight="bold")
    tick_idx = list(range(0, len(sub2), 6))
    ax2.set_xticks(tick_idx)
    ax2.set_xticklabels([sub2.index[i] for i in tick_idx], rotation=30, ha="right")
    ax2.grid(alpha=0.3)
    lines = l1 + l2
    ax2.legend(lines, [l.get_label() for l in lines], loc="upper left", fontsize=9)

    plt.tight_layout()
    plt.savefig(reports_dir / "commodity_trends.png", bbox_inches="tight")
    plt.close(fig)

    # 2. World Bank Production & Food Trade Balance Overview
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), dpi=150)
    pt = prod_trade_df.sort_values("cereal_production_mmt", ascending=True)
    axes[0].barh(pt["country_iso3"], pt["cereal_production_mmt"], color="#2E6B9E")
    axes[0].set_title("Latest Annual Cereal Production (Million MT)", fontweight="bold")
    axes[0].set_xlabel("Million Metric Tons (MMT)")
    axes[0].grid(axis="x", alpha=0.3)

    pt2 = prod_trade_df.sort_values("net_food_trade_balance_pp", ascending=True)
    bar_colors = ["#C0392B" if v < 0 else "#27AE60" for v in pt2["net_food_trade_balance_pp"]]
    axes[1].barh(pt2["country_iso3"], pt2["net_food_trade_balance_pp"], color=bar_colors)
    axes[1].axvline(0, color="#333333", linewidth=1)
    axes[1].set_title("Net Food Trade Share (Exports % - Imports % of Merchandise)", fontweight="bold")
    axes[1].set_xlabel("Percentage Points (pp)")
    axes[1].grid(axis="x", alpha=0.3)

    plt.tight_layout()
    plt.savefig(reports_dir / "production_trade_overview.png", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    proc_dir = root / "data" / "processed"
    reports_dir = root / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    clean_df = pd.read_csv(proc_dir / "commodity_prices_clean.csv")
    monthly_df = pd.read_csv(reports_dir / "sql_monthly_summary.csv")
    quarterly_df = pd.read_csv(reports_dir / "sql_quarterly_fx_attribution.csv")
    spikes_df = pd.read_csv(reports_dir / "sql_top_spike_events.csv")
    prod_trade_df = pd.read_csv(reports_dir / "sql_production_trade_summary.csv")
    outliers_df = clean_df[(clean_df["is_price_iqr_outlier"] == 1) | (clean_df["is_return_z_outlier"] == 1)].copy()

    build_charts_png(monthly_df, prod_trade_df, reports_dir)

    wb = openpyxl.Workbook()
    ws_dash = wb.active
    ws_dash.title = "Executive_Dashboard"

    ws_dash["A1"] = "CFCO Food Commodity Market Analysis — Executive Dashboard"
    ws_dash["A1"].font = Font(size=14, bold=True, color="1F4E78")
    ws_dash["A2"] = "Standardized USD/MT, INR/MT & AUD/MT | Linked Live Formulas & World Bank Production/Trade"
    ws_dash["A2"].font = Font(italic=True, size=10, color="555555")

    headers = [
        "Commodity",
        "Months Covered",
        "Overall Avg (USD/MT)",
        "Peak Monthly Avg (USD/MT)",
        "Lowest Monthly Avg (USD/MT)",
        "Avg Local Price (INR/MT)",
        "Avg Annualized Vol (%)",
        "Range Spread Flag",
    ]
    ws_dash.append([])
    ws_dash.append(headers)
    style_header(ws_dash, 4, len(headers))

    m_rows = len(monthly_df) + 1
    commodities = ["Wheat", "Corn", "Soybeans", "Sugar", "Live_Cattle"]
    for idx, comm in enumerate(commodities, start=5):
        ws_dash.cell(row=idx, column=1, value=comm)
        ws_dash.cell(row=idx, column=2, value=f'=COUNTIF(Monthly_Summary!$A$2:$A${m_rows}, A{idx})')
        ws_dash.cell(row=idx, column=3, value=f'=IFERROR(AVERAGEIF(Monthly_Summary!$A$2:$A${m_rows}, A{idx}, Monthly_Summary!$E$2:$E${m_rows}), 0)')
        ws_dash.cell(row=idx, column=4, value=f'=IFERROR(MAXIFS(Monthly_Summary!$E$2:$E${m_rows}, Monthly_Summary!$A$2:$A${m_rows}, A{idx}), 0)')
        ws_dash.cell(row=idx, column=5, value=f'=IFERROR(MINIFS(Monthly_Summary!$E$2:$E${m_rows}, Monthly_Summary!$A$2:$A${m_rows}, A{idx}), 0)')
        ws_dash.cell(row=idx, column=6, value=f'=IFERROR(AVERAGEIF(Monthly_Summary!$A$2:$A${m_rows}, A{idx}, Monthly_Summary!$I$2:$I${m_rows}), 0)')
        ws_dash.cell(row=idx, column=7, value=f'=IFERROR(AVERAGEIF(Monthly_Summary!$A$2:$A${m_rows}, A{idx}, Monthly_Summary!$L$2:$L${m_rows}), 0)')
        ws_dash.cell(row=idx, column=8, value=f'=IF((D{idx}-E{idx})/C{idx}>0.5, "High Spread (>50%)", "Moderate Spread")')
        for c in (3, 4, 5, 6, 7):
            ws_dash.cell(row=idx, column=c).number_format = "#,##0.00"

    # Pivot Matrix for Line Chart
    pivot_usd = (
        monthly_df.pivot(index="year_month", columns="commodity_name", values="avg_usd_mt")
        .reset_index()
        .sort_values("year_month")
    )
    ws_piv = write_df_sheet(wb, "Monthly_Pivot_Matrix", pivot_usd)

    line_chart = LineChart()
    line_chart.title = "Monthly Average Price Trend (USD/MT) — Grains, Soybeans & Sugar"
    line_chart.y_axis.title = "USD / Metric Ton"
    line_chart.x_axis.title = "Month"
    line_chart.height = 11
    line_chart.width = 20
    piv_rows = len(pivot_usd) + 1
    cats = Reference(ws_piv, min_col=1, min_row=2, max_row=piv_rows)
    for col_idx in (2, 4, 5, 6):
        data_ref = Reference(ws_piv, min_col=col_idx, min_row=1, max_row=piv_rows)
        line_chart.add_data(data_ref, titles_from_data=True)
    line_chart.set_categories(cats)
    ws_dash.add_chart(line_chart, "A12")

    bar_chart = BarChart()
    bar_chart.title = "Overall vs Peak Monthly Average Price (USD/MT)"
    bar_chart.y_axis.title = "USD / Metric Ton"
    bar_chart.height = 11
    bar_chart.width = 16
    bar_data = Reference(ws_dash, min_col=3, max_col=4, min_row=4, max_row=9)
    bar_cats = Reference(ws_dash, min_col=1, min_row=5, max_row=9)
    bar_chart.add_data(bar_data, titles_from_data=True)
    bar_chart.set_categories(bar_cats)
    ws_dash.add_chart(bar_chart, "J12")
    auto_fit_columns(ws_dash, max_width=28)

    # Supporting sheets
    ws_m = write_df_sheet(wb, "Monthly_Summary", monthly_df)
    add_pos_neg_conditional_formatting(ws_m, "M", 2, len(monthly_df) + 1)

    ws_q = write_df_sheet(wb, "FX_Attribution_Quarterly", quarterly_df)
    add_pos_neg_conditional_formatting(ws_q, "J", 2, len(quarterly_df) + 1)
    add_pos_neg_conditional_formatting(ws_q, "K", 2, len(quarterly_df) + 1)
    add_pos_neg_conditional_formatting(ws_q, "L", 2, len(quarterly_df) + 1)

    ws_pt = write_df_sheet(wb, "Production_and_Trade", prod_trade_df)
    pt_chart = BarChart()
    pt_chart.title = "Latest Annual Cereal Production by Major Country (MMT)"
    pt_chart.y_axis.title = "Million Metric Tons"
    pt_chart.height = 10
    pt_chart.width = 16
    pt_data = Reference(ws_pt, min_col=5, max_col=5, min_row=1, max_row=len(prod_trade_df) + 1)
    pt_cats = Reference(ws_pt, min_col=2, min_row=2, max_row=len(prod_trade_df) + 1)
    pt_chart.add_data(pt_data, titles_from_data=True)
    pt_chart.set_categories(pt_cats)
    ws_pt.add_chart(pt_chart, "A11")

    write_df_sheet(wb, "Top_Spike_Events", spikes_df)
    write_df_sheet(wb, "Outlier_Audit", outliers_df.head(500))

    xlsx_path = reports_dir / "Food_Commodity_Market_Analysis.xlsx"
    wb.save(xlsx_path)
    print(f"Saved enhanced Excel workbook -> {xlsx_path}")


if __name__ == "__main__":
    main()
