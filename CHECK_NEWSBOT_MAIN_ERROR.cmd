@echo off
title MEPZ NewsBot Main Error Check

set BASE=E:\Python project for bot\NewsExportImport
set PY=E:\Python\Python314\python.exe
set LOG=%BASE%\logs\main_newsbot_error_check_%date:~-4%-%date:~3,2%-%date:~0,2%.log

cd /d "%BASE%"

echo ======================================== > "%LOG%"
echo MEPZ MAIN NEWSBOT ERROR CHECK >> "%LOG%"
echo Started at %date% %time% >> "%LOG%"
echo ======================================== >> "%LOG%"

echo Removing old lock file...
del "%BASE%\newsbot_running.lock" /f /q 2>nul

echo.
echo Running main newsbot.py...
echo Running main newsbot.py... >> "%LOG%"
"%PY%" newsbot.py --once >> "%LOG%" 2>&1

echo.
echo Running desk_collector.py...
echo Running desk_collector.py... >> "%LOG%"
"%PY%" desk_collector.py >> "%LOG%" 2>&1

echo.
echo Checking database category count...
echo Checking database category count... >> "%LOG%"

"%PY%" - <<PYCODE >> "%LOG%" 2>&1
import sqlite3
from pathlib import Path
from datetime import datetime

db = Path(r"E:\Python project for bot\NewsExportImport\data\trade_news.db")
print("DB exists:", db.exists())
print("DB path:", db)

if db.exists():
    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row

    tables = [r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    print("Tables:", tables)

    if "articles" in tables:
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(articles)")]
        print("Columns:", cols)

        print("\nLatest 20 rows:")
        for r in conn.execute("SELECT rowid,* FROM articles ORDER BY rowid DESC LIMIT 20"):
            d = dict(r)
            title = d.get("title") or d.get("headline") or ""
            cat = d.get("category") or d.get("desk") or d.get("news_category") or ""
            src = d.get("source") or d.get("publisher") or ""
            pub = d.get("published") or d.get("published_at") or d.get("created_at") or ""
            print(r["rowid"], "|", cat, "|", src, "|", pub, "|", str(title)[:120])

        print("\nCategory count:")
        category_col = None
        for c in ["category", "desk", "news_category", "section"]:
            if c in cols:
                category_col = c
                break

        if category_col:
            for r in conn.execute(f"SELECT {category_col} AS cat, COUNT(*) AS c FROM articles GROUP BY {category_col} ORDER BY c DESC"):
                print(r["cat"], "=", r["c"])
        else:
            print("No category column found.")

    conn.close()
PYCODE

echo.
echo ========================================
echo ERROR CHECK COMPLETED
echo Log file:
echo %LOG%
echo ========================================
notepad "%LOG%"
pause


