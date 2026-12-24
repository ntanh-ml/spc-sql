"""Step 2: run every query in truy_van.sql, print the results and save them to ket_qua/sql.md.

Run:  python chay_sql.py
"""
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).parent


def load_queries() -> dict:
    """Split truy_van.sql at the lines "-- [name]". Returns {name: sql}."""
    text = (HERE / "truy_van.sql").read_text(encoding="utf-8")
    parts = re.split(r"^-- \[(\w+)\]\s*$", text, flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2]))


def run(con, sql):
    """Return (column names, rows)."""
    cursor = con.execute(sql)
    return [c[0] for c in cursor.description], cursor.fetchall()


def to_markdown(columns, rows) -> str:
    if not rows:
        return "（0 列 rows）"
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    lines += ["| " + " | ".join("" if v is None else str(v) for v in row) + " |" for row in rows]
    return "\n".join(lines)


if __name__ == "__main__":
    con = sqlite3.connect(HERE / "du_lieu" / "nap_chai.db")
    report = ["# SQL 查詢結果 Query results", "", "模擬資料，非實廠數據。由 `chay_sql.py` 產生。"]
    for name, sql in load_queries().items():
        title = sql.strip().splitlines()[0].removeprefix("-- ")
        report += ["", f"## {name}", "", title, "", to_markdown(*run(con, sql))]
    con.close()
    text = "\n".join(report) + "\n"
    (HERE / "ket_qua" / "sql.md").write_text(text, encoding="utf-8")
    sys.stdout.reconfigure(errors="replace")    # Chinese Windows (cp950) has no X-bar sign when output goes to a file
    print(text)
