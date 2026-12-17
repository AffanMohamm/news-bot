@echo off
title MEPZ NewsBot - Daily Run

echo =====================================================
echo MEPZ NewsBot Daily Run Started
echo =====================================================

cd /d "E:\Python project for bot\NewsExportImport"

echo.
echo Step 1: Running main newsbot...
python newsbot.py --once

echo.
echo Step 2: Running FTA / MEPZ-TAP / India desk collector...
python desk_collector.py

echo.
echo Step 3: Running Central SEZ 30-day collector...
if exist central_sez_month_collector.py (
    python central_sez_month_collector.py
python official_central_sez_site_collector.py
) else (
    echo central_sez_month_collector.py not found. Skipping Central SEZ collector.
)

echo.
echo Step 4: Cleaning duplicate news...
python clean_duplicate_news.py
python generate_pdf_from_sqlite.py
python notify_news_ready.py

echo.
echo Step 5: Final database health check...
python "E:\Python project for bot\final_health_check.py"

echo.
echo =====================================================
echo Daily news run completed.
echo Now open start_website.bat from MEPZDashboard folder.
echo =====================================================

pause



