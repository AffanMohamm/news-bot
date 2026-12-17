$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

Set-Location "E:\Python project for bot\NewsExportImport"

if (!(Test-Path ".\logs")) {
    New-Item -ItemType Directory -Path ".\logs" | Out-Null
}

$log = "E:\Python project for bot\NewsExportImport\logs\daily_news_update.log"

Add-Content $log "========================================"
Add-Content $log "Daily news update started at $(Get-Date)"

Remove-Item ".\newsbot_running.lock" -Force -ErrorAction SilentlyContinue

E:\Python\Python314\python.exe newsbot.py --once >> $log 2>&1
E:\Python\Python314\python.exe desk_collector.py >> $log 2>&1
E:\Python\Python314\python.exe central_sez_month_collector.py >> $log 2>&1
E:\Python\Python314\python.exe official_central_sez_site_collector.py >> $log 2>&1
E:\Python\Python314\python.exe clean_duplicate_news.py >> $log 2>&1
E:\Python\Python314\python.exe generate_pdf_from_sqlite.py --slot evening >> $log 2>&1
E:\Python\Python314\python.exe notify_news_ready.py >> $log 2>&1

Add-Content $log "Daily news update finished at $(Get-Date)"
Add-Content $log "========================================"


