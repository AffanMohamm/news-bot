from pathlib import Path
from datetime import datetime
import re
import zipfile
from openpyxl import Workbook

BASE = Path(r"E:\Python project for bot\NewsExportImport")
NEWSBOT = BASE / "newsbot.py"

text = NEWSBOT.read_text(encoding="utf-8", errors="ignore")

possible_files = set()

# Find all .xlsx paths written inside newsbot.py
for match in re.findall(r'["\']([^"\']+\.xlsx)["\']', text, flags=re.IGNORECASE):
    p = Path(match)

    if not p.is_absolute():
        p = BASE / p

    possible_files.add(p)

# Common fallback names
possible_files.add(BASE / "Insight News bot.xlsx")
possible_files.add(BASE / "NewsBotOutput" / "Insight News bot.xlsx")

print("Checking Excel files...")

fixed_any = False

for excel_path in sorted(possible_files):
    if not excel_path.exists():
        continue

    print("Found:", excel_path)

    is_bad = False

    try:
        with zipfile.ZipFile(excel_path, "r") as z:
            names = z.namelist()
            if "[Content_Types].xml" not in names:
                is_bad = True
    except Exception:
        is_bad = True

    if is_bad:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = excel_path.with_name(excel_path.stem + "_CORRUPT_" + stamp + excel_path.suffix)

        excel_path.rename(backup)
        print("Corrupt Excel moved to:")
        print(backup)

        # Create a clean placeholder workbook so openpyxl can open it
        wb = Workbook()
        ws = wb.active
        ws.title = "News"
        ws.append([
            "title",
            "source",
            "published",
            "category",
            "summary",
            "trade_impact",
            "sez_relevance",
            "tap_relevance",
            "url",
        ])
        wb.save(excel_path)

        print("Fresh Excel created:")
        print(excel_path)

        fixed_any = True
    else:
        print("Excel is OK:", excel_path)

if not fixed_any:
    print("No corrupt Excel file found from detected paths.")
    print("If newsbot still fails, send the exact excel_path line from newsbot.py setup_excel().")
else:
    print("Excel corruption repair completed.")


