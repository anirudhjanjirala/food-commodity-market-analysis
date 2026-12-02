"""Build multi-sheet Excel reporting workbook with formulas, charts, and summary PNG."""

from pathlib import Path
import matplotlib.pyplot as plt
import openpyxl
from openpyxl.chart import BarChart, LineChart, Reference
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
        cell.alignment = Alignment(horizontal="center", vertical="center")


def auto_fit_columns(ws, max_width: int = 24) -> None:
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


def build_charts_png(monthly_df: pd.DataFrame, out_path: Path) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(11, 7.5), dpi=150)

    # Panel 1: Grains & Oilseeds + Sugar (USD/MT)
    sub1 = monthly_df[monthly_df["commodity_name"].isin(["Wheat", "Corn", "Soybeans", "Sugar"])].copy()
    piv1 = sub1.pivot(index="year_month", columns="commodity_name", values="avg_usd_mt")
    piv1.plot(ax=axes[0], linewidth=2)
    axes[0].set_title("Monthly Average Food Commodity Prices (USD / Metric Ton)", fontsize=12, fontweight="bold")
    axes[0].set_ylabel("USD / MT")
    axes[0].set_xlabel("")
    axes[0].grid(alpha=0.3)
    axes[0].legend(loc="upper right", ncol=4, fontsize=9)

    # Panel 2: Live Cattle (USD/MT vs AUD/MT proxy scale via dual axis or direct USD/MT)
    sub2 = monthly_df[monthly_df["commodity_name"] == "Live_Cattle"].set_index("year_month")
    axes[1].plot(sub2.index, sub2["avg_usd_mt"], color="#8B0000", linewidth=2, label="Live Cattle (USD/MT)")
    axes[1].set_title("Live Cattle Monthly Average Price (USD / Metric Ton)", fontsize=12, fontweight="bold")
    axes[1].set_ylabel("USD / MT")
    axes[1].set_xlabel("Month")
    axes[1].grid(alpha=0.3)
    tick_idx = list(range(0, len(sub2), 6))
    axes[1].set_xticks(tick_idx)
    axes[1].set_xticklabels([sub2.index[i] for i in tick_idx], rotation=30, ha="right")
    axes[1].legend(loc="upper left", fontsize=9)

    plt.tight_layout()
    plt.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    proc_dir = root / "data" / "processed"
    reports_dir = root / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    clean_df = pd.read_csv(proc_dir / "commodity_prices_clean.csv")
    monthly_df = pd.read_csv(reports_dir / "sql_monthly_summary.csv")
    quarterly_df = pd.read_csv(reports_dir / "sql_quarterly_summary.csv")
    outliers_df = clean_df[(clean_df["is_price_iqr_outlier"] == 1) | (clean_df["is_return_z_outlier"] == 1)].copy()

    # Build static chart image for README & Weekly Note
    build_charts_png(monthly_df, reports_dir / "commodity_trends.png")

    wb = openpyxl.Workbook()
    ws_dash = wb.active
    ws_dash.title = "Executive_Dashboard"

    ws_dash["A1"] = "CFCO Food Commodity Market Analysis — Executive Dashboard"
    ws_dash["A1"].font = Font(size=14, bold=True, color="1F4E78")
    ws_dash["A2"] = "Standardized to USD/MT & INR/MT | Dynamic Excel Formulas Linked to Monthly_Summary"
    ws_dash["A2"].font = Font(italic=True, size=10, color="555555")

    # KPI Summary Table using live Excel formulas referencing Monthly_Summary
    headers = [
        "Commodity",
        "Months Covered",
        "Overall Avg (USD/MT)",
        "Peak Monthly Avg (USD/MT)",
        "Lowest Monthly Avg (USD/MT)",
        "Avg Local Price (INR/MT)",
        "Latest Month Volatility Flag",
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
        ws_dash.cell(row=idx, column=7, value=f'=IF((D{idx}-E{idx})/C{idx}>0.5, "High Spread (>50%)", "Moderate Spread")')
        for c in (3, 4, 5, 6):
            ws_dash.cell(row=idx, column=c).number_format = "#,##0.00"

    # Pivot-ready Monthly Pivot Matrix sheet for native Excel charts
    pivot_usd = (
        monthly_df.pivot(index="year_month", columns="commodity_name", values="avg_usd_mt")
        .reset_index()
        .sort_values("year_month")
    )
    ws_piv = write_df_sheet(wb, "Monthly_Pivot_Matrix", pivot_usd)

    # Add Line Chart (Grains & Oilseeds + Sugar) on Executive Dashboard
    line_chart = LineChart()
    line_chart.title = "Monthly Average Price Trend (USD/MT) — Grains, Soybeans & Sugar"
    line_chart.y_axis.title = "USD / Metric Ton"
    line_chart.x_axis.title = "Month"
    line_chart.height = 11
    line_chart.width = 20

    piv_rows = len(pivot_usd) + 1
    # Columns in pivot_usd: 1=year_month, 2=Corn, 3=Live_Cattle, 4=Soybeans, 5=Sugar, 6=Wheat
    cats = Reference(ws_piv, min_col=1, min_row=2, max_row=piv_rows)
    for col_idx in (2, 4, 5, 6):
        data_ref = Reference(ws_piv, min_col=col_idx, min_row=1, max_row=piv_rows)
        line_chart.add_data(data_ref, titles_from_data=True)
    line_chart.set_categories(cats)
    ws_dash.add_chart(line_chart, "A12")

    # Add Bar Chart comparing Overall vs Peak Avg USD/MT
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

    # Write supporting sheets
    write_df_sheet(wb, "Monthly_Summary", monthly_df)
    write_df_sheet(wb, "Quarterly_Summary", quarterly_df)
    write_df_sheet(wb, "Outlier_Audit", outliers_df.head(500))
    write_df_sheet(wb, "Clean_Data_Recent", clean_df.sort_values(["date", "commodity"], ascending=[False, True]).head(500))

    xlsx_path = reports_dir / "Food_Commodity_Market_Analysis.xlsx"
    wb.save(xlsx_path)
    print(f"Saved Excel workbook -> {xlsx_path}")


if __name__ == "__main__":
    main()
