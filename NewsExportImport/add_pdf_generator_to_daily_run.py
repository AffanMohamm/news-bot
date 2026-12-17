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
python generate_pdf_from_sqlite.py

python "E:\Python project for bot\final_health_check.py"

pause
'''
else:
    text = path.read_text(encoding="utf-8", errors="ignore")

    if "generate_pdf_from_sqlite.py" not in text:
        if "python clean_duplicate_news.py" in text:
            text = text.replace(
                "python clean_duplicate_news.py",
                "python clean_duplicate_news.py\npython generate_pdf_from_sqlite.py"
            )
        else:
            text += "\npython generate_pdf_from_sqlite.py\n"

path.write_text(text, encoding="utf-8")

print("run_all_news.bat updated.")
print("PDF generator added to daily run.")



