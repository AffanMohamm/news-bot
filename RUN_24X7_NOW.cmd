@echo off
title MEPZ 24x7 Website + Afternoon News Run

echo ========================================
echo MEPZ 24x7 SYSTEM STARTING
echo ========================================

echo.
echo 1. Stopping old website if running...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*streamlit*' -or $_.CommandLine -like '*dashboard.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"

echo.
echo 2. Starting website for all office systems...
start "MEPZ Website" /min cmd /c "cd /d ""E:\Python project for bot\MEPZDashboard"" && ""E:\Python\Python314\python.exe"" -m streamlit run dashboard.py --server.address 0.0.0.0 --server.port 8501 --server.headless true --client.toolbarMode minimal --browser.gatherUsageStats false"

timeout /t 10

echo.
echo 3. Website listening check. It must show 0.0.0.0:8501
netstat -ano | findstr :8501

echo.
echo 4. This system IP address. Other systems must open this IP with :8501
ipconfig | findstr /i "IPv4"

echo.
echo 5. Running afternoon newsbot now...
powershell -NoProfile -ExecutionPolicy Bypass -File "C:\MEPZ_Auto\run_news_slot_no_admin.ps1" -Slot afternoon -Force

echo.
echo 6. Latest PDF check...
powershell -NoProfile -Command "Get-ChildItem 'E:\Python project for bot\NewsExportImport\NewsBotOutput' -Filter '*.pdf' | Sort-Object LastWriteTime -Descending | Select-Object -First 5 Name,LastWriteTime"

echo.
echo ========================================
echo DONE.
echo Open website on this system:
echo http://localhost:8501
echo.
echo Other systems must open:
echo http://THIS-SYSTEM-IP:8501
echo ========================================
pause


