import sqlite3
from pathlib import Path
from datetime import datetime

db = Path(r"E:\Python project for bot\NewsExportImport\data\trade_news.db")

print("=" * 80)
print("MEPZ SERVER DATABASE CHECK")
print("=" * 80)
print("DB:", db)
print("Exists:", db.exists())

if not db.exists():
    raise SystemExit("Database file not found.")

print("Last modified:", datetime.fromtimestamp(db.stat().st_mtime))
print("Size:", db.stat().st_size, "bytes")

con = sqlite3.connect(str(db))
con.row_factory = sqlite3.Row

tables = [r["name"] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
print("\nTables:")
for t in tables:
    print(" -", t)

table = "articles" if "articles" in tables else (tables[0] if tables else None)
if not table:
    raise SystemExit("No tables found.")

print("\nUsing table:", table)

cols = [r["name"] for r in con.execute(f"PRAGMA table_info({table})")]
print("\nColumns:")
for c in cols:
    print(" -", c)

print("\nLatest 30 rows:")
rows = con.execute(f"SELECT rowid, * FROM {table} ORDER BY rowid DESC LIMIT 30").fetchall()

for r in rows:
    d = dict(r)
    title = d.get("title") or d.get("headline") or d.get("news_title") or ""
    category = d.get("category") or d.get("news_category") or d.get("section") or d.get("desk") or ""
    source = d.get("source") or d.get("publisher") or ""
    date_value = (
        d.get("published_at")
        or d.get("published")
        or d.get("published_date")
        or d.get("created_at")
        or d.get("date")
        or d.get("inserted_at")
        or ""
    )
    print(d.get("rowid"), "|", date_value, "|", category, "|", source, "|", str(title)[:120])

print("\nCategory count:")
category_col = None
for c in ["category", "news_category", "section", "desk"]:
    if c in cols:
        category_col = c
        break

if category_col:
    for r in con.execute(f"SELECT {category_col} AS cat, COUNT(*) AS cnt FROM {table} GROUP BY {category_col} ORDER BY cnt DESC"):
        print(r["cat"], "=", r["cnt"])
else:
    print("No category column found.")

con.close()
print("\nCHECK COMPLETED")