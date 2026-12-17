import sqlite3
from pathlib import Path

DB = Path(r"E:\Python project for bot\NewsExportImport\data\trade_news.db")
DASHBOARD_DB_FILE = Path(r"E:\Python project for bot\MEPZDashboard\database.py")

def clean_category(cat):
    s = str(cat or "").strip()
    u = s.upper()

    if not s:
        return "Uncategorized"

    keep_prefixes = (
        "FTA -",
        "MEPZ / TAP",
        "SEEPZ",
        "KASEZ",
        "NSEZ",
        "VSEZ",
        "FSEZ",
        "CSEZ",
        "India -",
        "Global Trade",
        "SEZ Updates",
    )

    if s.startswith(keep_prefixes):
        return s

    if "LOGISTICS" in u or "INDUSTRIAL" in u:
        return "India - Logistics"
    if "MANUFACTURING" in u or "INDUSTRY" in u:
        return "India - Manufacturing"
    if "ECONOMY" in u or "FINANCE" in u:
        return "India - Economy Finance"
    if "POLICY" in u or "COMPLIANCE" in u:
        return "India - Policy Compliance"
    if "TRADE UPDATES" in u:
        return "India - Exports Imports"
    if "GLOBAL" in u or "EMERGING" in u:
        return "Global Trade / Emerging"
    if "SEZ UPDATES" in u:
        return "SEZ Updates"

    return s

print("=" * 80)
print("MEPZ SERVER NEWS DISPLAY REPAIR - FIXED")
print("=" * 80)
print("DB:", DB)

if not DB.exists():
    raise SystemExit("Database not found.")

con = sqlite3.connect(str(DB))
con.row_factory = sqlite3.Row

tables = [r["name"] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
print("Tables:", tables)

for table in ["articles", "news"]:
    if table not in tables:
        continue

    cols = [r["name"] for r in con.execute(f'PRAGMA table_info("{table}")')]

    if "category" not in cols:
        print("No category column in", table)
        continue

    rows = con.execute(f'SELECT rowid AS rid, category FROM "{table}"').fetchall()

    changed = 0

    for r in rows:
        rid = r["rid"]
        old = r["category"]
        new = clean_category(old)

        if new != old:
            con.execute(f'UPDATE "{table}" SET category=? WHERE rowid=?', (new, rid))
            changed += 1

    print("Cleaned", changed, "category rows in", table)

con.commit()

print("\nLatest 20 articles after category repair:")
for r in con.execute("SELECT published_date, category, source, title FROM articles ORDER BY id DESC LIMIT 20"):
    print(r["published_date"], "|", r["category"], "|", r["source"], "|", str(r["title"])[:100])

print("\nCategory count after repair:")
for r in con.execute("SELECT category, COUNT(*) AS c FROM articles GROUP BY category ORDER BY c DESC LIMIT 40"):
    print(r["category"], "=", r["c"])

con.close()

PATCH = r'''

# ---------- SERVER E DRIVE FINAL DATABASE OVERRIDE ----------
from pathlib import Path as _MEPZ_Path
import sqlite3 as _MEPZ_sqlite3

MEPZ_SERVER_DB_PATH = _MEPZ_Path(r"E:\Python project for bot\NewsExportImport\data\trade_news.db")

def get_connection():
    conn = _MEPZ_sqlite3.connect(str(MEPZ_SERVER_DB_PATH), check_same_thread=False)
    conn.row_factory = _MEPZ_sqlite3.Row
    return conn
# ---------- END SERVER E DRIVE FINAL DATABASE OVERRIDE ----------
'''

with open(DASHBOARD_DB_FILE, "a", encoding="utf-8") as f:
    f.write(PATCH)

print("\nDashboard database path forced to E drive.")
print("REPAIR COMPLETED.")