from pathlib import Path
import shutil
from datetime import datetime

FINAL_DIR = Path(r"E:\Python project for bot\NewsExportImport\NewsBotOutput")
FINAL_DIR.mkdir(parents=True, exist_ok=True)

today_text = datetime.now().strftime("%Y-%m-%d")

search_dirs = [
    Path(r"E:\Python project for bot\NewsExportImport"),
    Path(r"E:\Python project for bot\MEPZDashboard"),
    Path(r"C:\Users\Administrator\Downloads"),
    Path.home() / "Downloads",
]

pdfs = []

for folder in search_dirs:
    if not folder.exists():
        continue

    try:
        for pdf in folder.rglob("*.pdf"):
            if pdf.is_file() and today_text in pdf.name:
                pdfs.append(pdf)
    except Exception:
        pass

if not pdfs:
    print("No PDF with today's date found.")
    print("Today expected in filename:", today_text)
    raise SystemExit(1)

latest_pdf = max(pdfs, key=lambda p: p.stat().st_mtime)
target_pdf = FINAL_DIR / latest_pdf.name

if latest_pdf.resolve() != target_pdf.resolve():
    shutil.copy2(latest_pdf, target_pdf)

print("Today PDF copied to local output folder.")
print("Source PDF:", latest_pdf)
print("Final PDF:", target_pdf)


