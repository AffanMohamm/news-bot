import sqlite3
from pathlib import Path
from datetime import datetime

DB = Path(r"E:\Python project for bot\NewsExportImport\data\trade_news.db")

print("=" * 80)
print("FIXING CATEGORY DESK DISPLAY")
print("=" * 80)
print("DB:", DB)

if not DB.exists():
    raise SystemExit("Database not found")

def fixed_category(old):
    s = str(old or "").strip()
    u = s.upper()

    if not s:
        return "📊 TRADE UPDATES"

    # Logistics
    if "LOGISTICS" in u or "INDUSTRIAL" in u or "PORT" in u or "CARGO" in u or "CHENNAI AIRPORT" in u:
        return "🚚 LOGISTICS & INDUSTRIAL"

    # Manufacturing
    if "MANUFACTURING" in u or "INDUSTRY" in u or "SEMICONDUCTOR" in u or "CHIPS" in u or "SOLAR" in u:
        return "🏭 MANUFACTURING & INDUSTRY"

    # Policy
    if "POLICY" in u or "COMPLIANCE" in u or "TARIFF" in u or "CUSTOMS" in u or "DUTY" in u or "DGFT" in u:
        return "📜 POLICY & COMPLIANCE"

    # Economy
    if "ECONOMY" in u or "FINANCE" in u or "RBI" in u or "RUPEE" in u or "BANK" in u or "MARKET" in u:
        return "💰 ECONOMY & FINANCE"

    # SEZ
    if "SEZ" in u or "MEPZ" in u or "TAP" in u or "SEEPZ" in u or "KASEZ" in u or "NSEZ" in u or "VSEZ" in u or "FSEZ" in u or "CSEZ" in u:
        return "📊 SEZ UPDATES"

    # Global
    if "GLOBAL" in u or "EMERGING" in u or "EU" in u or "GERMANY" in u or "UNITED STATES" in u or "UNITED KINGDOM" in u or "UAE" in u or "ASEAN" in u:
        return "🌐 GLOBAL & EMERGING TRADE"

    # Trade / FTA / export import
    if "FTA" in u or "TRADE" in u or "EXPORT" in u or "IMPORT" in u:
        return "📊 TRADE UPDATES"

    return "📊 TRADE UPDATES"

con = sqlite3.connect(str(DB))
con.row_factory = sqlite3.Row

tables = [r["name"] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
print("Tables:", tables)

for table in ["articles", "news"]:
    if table not in tables:
        continue

    cols = [r["name"] for r in con.execute(f'PRAGMA table_info("{table}")')]
    if "category" not in cols:
        print("Skipping table without category:", table)
        continue

    rows = con.execute(f'SELECT rowid AS rid, category, title FROM "{table}"').fetchall()
    changed = 0

    for r in rows:
        old_category = r["category"]
        title = r["title"] if "title" in r.keys() else ""
        combined = str(old_category or "") + " " + str(title or "")
        new_category = fixed_category(combined)

        if old_category != new_category:
            con.execute(
                f'UPDATE "{table}" SET category=? WHERE rowid=?',
                (new_category, r["rid"])
            )
            changed += 1

    print("Fixed", changed, "rows in", table)

con.commit()

print("\nLatest 30 articles after fix:")
for r in con.execute("SELECT published_date, category, source, title FROM articles ORDER BY id DESC LIMIT 30"):
    print(r["published_date"], "|", r["category"], "|", r["source"], "|", str(r["title"])[:100])

print("\nFinal category count:")
for r in con.execute("SELECT category, COUNT(*) AS c FROM articles GROUP BY category ORDER BY c DESC"):
    print(r["category"], "=", r["c"])

con.close()

print("\nCATEGORY DESK FIX COMPLETED")
print("Now restart website.")