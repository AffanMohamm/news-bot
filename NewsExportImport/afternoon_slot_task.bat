@echo off
cd /d "E:\Python project for bot\NewsExportImport"

if not exist "E:\Python project for bot\NewsExportImport\logs" mkdir "E:\Python project for bot\NewsExportImport\logs"

echo ======================================== >> "E:\Python project for bot\NewsExportImport\logs\scheduled_afternoon_task.log"
echo Afternoon scheduled task started at %date% %time% >> "E:\Python project for bot\NewsExportImport\logs\scheduled_afternoon_task.log"

"E:\Python\Python314\python.exe" "E:\Python project for bot\NewsExportImport\run_news_slot_once.py" afternoon --force >> "E:\Python project for bot\NewsExportImport\logs\scheduled_afternoon_task.log" 2>&1

echo Afternoon scheduled task finished at %date% %time% >> "E:\Python project for bot\NewsExportImport\logs\scheduled_afternoon_task.log"



