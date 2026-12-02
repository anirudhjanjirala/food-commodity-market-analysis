"""Execute SQL aggregation queries against SQLite and export CSV reports."""

from pathlib import Path
import sqlite3
import pandas as pd


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    db_path = root / "data" / "processed" / "commodity_market.db"
    sql_path = root / "sql" / "commodity_aggregations.sql"
    reports_dir = root / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    raw_sql = sql_path.read_text(encoding="utf-8")
    # Split on ';' and drop comment-only blocks
    statements = [
        stmt.strip()
        for stmt in raw_sql.split(";")
        if stmt.strip() and not all(line.strip().startswith("--") or not line.strip() for line in stmt.splitlines())
    ]

    output_names = [
        "sql_monthly_summary.csv",
        "sql_quarterly_summary.csv",
        "sql_yearly_outliers.csv",
    ]

    with sqlite3.connect(db_path) as conn:
        for stmt, fname in zip(statements, output_names):
            df = pd.read_sql_query(stmt, conn)
            out_file = reports_dir / fname
            df.to_csv(out_file, index=False)
            print(f"Exported {len(df)} rows -> {out_file.name}")


if __name__ == "__main__":
    main()
