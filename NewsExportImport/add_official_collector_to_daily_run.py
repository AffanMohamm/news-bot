from pathlib import Path

path = Path(r"E:\Python project for bot\NewsExportImport\run_all_news.bat")

if not path.exists():
    text = r'''@echo off
title MEPZ NewsBot - Daily Run

cd /d "E:\Python project for bot\NewsExportImport"

python newsbot.py --once
python desk_collector.py
python central_sez_month_collector.py
python official_central_sez_site_collector.py
python clean_duplicate_news.py

python "E:\Python project for bot\final_health_check.py"

pause
'''
else:
    text = path.read_text(encoding="utf-8", errors="ignore")

    if "official_central_sez_site_collector.py" not in text:
        text = text.replace(
            "python central_sez_month_collector.py",
            "python central_sez_month_collector.py\npython official_central_sez_site_collector.py"
        )

path.write_text(text, encoding="utf-8")

print("run_all_news.bat updated.")
print("Official Central SEZ website collector added.")



