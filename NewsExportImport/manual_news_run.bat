@echo off
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8

cd /d "E:\Python project for bot\NewsExportImport"

if not exist logs mkdir logs

echo ======================================== >> logs\manual_news_run.log
echo Manual news run started at %date% %time% >> logs\manual_news_run.log

"E:\Python\Python314\python.exe" newsbot.py --once >> logs\manual_news_run.log 2>&1

"E:\Python\Python314\python.exe" desk_collector.py >> logs\manual_news_run.log 2>&1

"E:\Python\Python314\python.exe" central_sez_month_collector.py >> logs\manual_news_run.log 2>&1

"E:\Python\Python314\python.exe" official_central_sez_site_collector.py >> logs\manual_news_run.log 2>&1

"E:\Python\Python314\python.exe" clean_duplicate_news.py >> logs\manual_news_run.log 2>&1

"E:\Python\Python314\python.exe" generate_pdf_from_sqlite.py --slot evening >> logs\manual_news_run.log 2>&1

"E:\Python\Python314\python.exe" notify_news_ready.py >> logs\manual_news_run.log 2>&1

echo Manual news run finished at %date% %time% >> logs\manual_news_run.log
echo ======================================== >> logs\manual_news_run.log

pause


