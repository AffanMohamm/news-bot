import sqlite3
import shutil
from pathlib import Path
from datetime import datetime

DB = Path(r"E:\Python project for bot\NewsExportImport\data\trade_news.db")

print("=" * 80)
print("FIX OLD WEBSITE TABS - CATEGORY / DESK REPAIR")
print("=" * 80)

if not DB.exists():
    raise SystemExit("Database not found: " + str(DB))

backup = DB.with_name("trade_news_BACKUP_BEFORE_TAB_FIX_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".db")
shutil.copy2(DB, backup)
print("Backup created:", backup)

def text_of(d):
    parts = []
    for k in [
        "title", "summary", "raw_text", "category", "source", "hashtags",
        "trade_impact", "sez_relevance", "tap_relevance", "country"
    ]:
        parts.append(str(d.get(k) or ""))
    return " ".join(parts).lower()

def classify_category(d):
    blob = text_of(d)

    # MEPZ / TAP first
    if any(k in blob for k in [
        "mepz", "madras export processing zone", "tap", "tamil nadu",
        "chennai", "sriperumbudur", "thoothukudi", "tuticorin",
        "ennore", "katupalli", "puducherry"
    ]):
        if "policy" in blob or "government" in blob or "scheme" in blob:
            return "MEPZ / TAP - Govt Policies"
        if "investment" in blob or "project" in blob or "facility" in blob:
            return "MEPZ / TAP - Investment"
        return "MEPZ / TAP - Tamil Nadu"

    # Central SEZ desk
    if any(k in blob for k in [
        "central sez", "sez online", "special economic zone", "seepz",
        "kasez", "nsez", "vsez", "fsez", "csez", "cochin sez",
        "kandla sez", "noida sez", "visakhapatnam sez", "falta sez",
        "board of approval", "unit approval committee"
    ]):
        if "seepz" in blob:
            return "SEEPZ - Mumbai"
        if "kasez" in blob or "kandla" in blob:
            return "KASEZ - Kandla SEZ"
        if "nsez" in blob or "noida" in blob:
            return "NSEZ - Noida"
        if "vsez" in blob or "visakhapatnam" in blob:
            return "VSEZ - Visakhapatnam"
        if "fsez" in blob or "falta" in blob:
            return "FSEZ - Falta"
        if "csez" in blob or "cochin" in blob:
            return "CSEZ - Cochin"
        return "SEZ Updates"

    # FTA desk
    if any(k in blob for k in [
        "fta", "free trade", "trade agreement", "ceta", "cepa", "ecta",
        "rules of origin", "preferential tariff", "tariff deal",
        "trade pact", "cbam"
    ]):
        if "united kingdom" in blob or "india-uk" in blob or "india uk" in blob or "britain" in blob:
            return "FTA - United Kingdom"
        if "united states" in blob or "india-us" in blob or "india us" in blob or "usa" in blob or "america" in blob:
            return "FTA - United States"
        if "europe" in blob or "eu " in blob or "european" in blob or "germany" in blob or "cbam" in blob:
            return "FTA - EU / Germany"
        if "uae" in blob or "middle east" in blob or "gcc" in blob:
            return "FTA - UAE / Middle East"
        if "australia" in blob:
            return "FTA - Australia"
        if "efta" in blob or "switzerland" in blob or "norway" in blob:
            return "FTA - EFTA"
        if "asean" in blob:
            return "FTA - ASEAN"
        if "japan" in blob:
            return "FTA - Japan"
        if "south korea" in blob or "korea" in blob:
            return "FTA - South Korea"
        if "latin america" in blob:
            return "FTA - Latin America"
        return "FTA - Global"

    # India desk
    if any(k in blob for k in [
        "logistics", "industrial", "cargo", "port", "airport", "shipping",
        "warehouse", "supply chain", "container", "freight"
    ]):
        return "India - Logistics"

    if any(k in blob for k in [
        "manufacturing", "industry", "factory", "semiconductor", "chips",
        "electronics", "solar", "chemicals", "textile", "automobile"
    ]):
        return "India - Manufacturing"

    if any(k in blob for k in [
        "economy", "finance", "rbi", "rupee", "bank", "market", "npa",
        "inflation", "gdp", "forex"
    ]):
        return "India - Economy Finance"

    if any(k in blob for k in [
        "policy", "compliance", "dgft", "customs", "duty", "notification",
        "regulation", "gst", "government"
    ]):
        return "India - Policy Compliance"

    if any(k in blob for k in [
        "export", "exports", "import", "imports", "exim", "commerce ministry",
        "msme"
    ]):
        return "India - Exports Imports"

    return "India - Exports Imports"

con = sqlite3.connect(str(DB))
con.row_factory = sqlite3.Row

tables = [r["name"] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
print("Tables:", tables)

for table in ["articles", "news"]:
    if table not in tables:
        continue

    cols = [r["name"] for r in con.execute(f'PRAGMA table_info("{table}")')]
    if "category" not in cols:
        print("Skipping, no category column:", table)
        continue

    rows = con.execute(f'SELECT rowid AS rid, * FROM "{table}"').fetchall()
    changed = 0

    for r in rows:
        d = dict(r)
        new_cat = classify_category(d)

        con.execute(f'UPDATE "{table}" SET category=? WHERE rowid=?', (new_cat, d["rid"]))
        changed += 1

        # Fix helper flags if columns exist
        blob = text_of(d)

        if "is_fta_related" in cols:
            is_fta = 1 if new_cat.startswith("FTA -") else 0
            con.execute(f'UPDATE "{table}" SET is_fta_related=? WHERE rowid=?', (is_fta, d["rid"]))

        if "is_mepz_relevant" in cols:
            is_mepz = 1 if new_cat.startswith("MEPZ / TAP") else 0
            con.execute(f'UPDATE "{table}" SET is_mepz_relevant=? WHERE rowid=?', (is_mepz, d["rid"]))

        if "is_tamil_nadu_related" in cols:
            is_tn = 1 if any(k in blob for k in ["tamil nadu", "chennai", "thoothukudi", "tuticorin", "sriperumbudur"]) else 0
            con.execute(f'UPDATE "{table}" SET is_tamil_nadu_related=? WHERE rowid=?', (is_tn, d["rid"]))

        if "is_logistics_related" in cols:
            is_log = 1 if new_cat == "India - Logistics" else 0
            con.execute(f'UPDATE "{table}" SET is_logistics_related=? WHERE rowid=?', (is_log, d["rid"]))

    print("Updated", changed, "rows in", table)

con.commit()

print("\nLatest 30 articles after fix:")
for r in con.execute("SELECT published_date, category, source, title FROM articles ORDER BY id DESC LIMIT 30"):
    print(r["published_date"], "|", r["category"], "|", r["source"], "|", str(r["title"])[:100])

print("\nCategory count after fix:")
for r in con.execute("SELECT category, COUNT(*) AS c FROM articles GROUP BY category ORDER BY c DESC LIMIT 50"):
    print(r["category"], "=", r["c"])

con.close()

print("\nOLD WEBSITE TAB FIX COMPLETED")
print("Now start old dashboard.py, not SERVER_FIXED_DASHBOARD.py")