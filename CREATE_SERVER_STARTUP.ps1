$AutoDir = "C:\MEPZ_Auto"
$Project = "E:\Python project for bot"
$Python = "E:\Python\Python314\python.exe"
$Dashboard = "E:\Python project for bot\MEPZDashboard"
$NewsBot = "E:\Python project for bot\NewsExportImport"
$LogDir = "E:\Python project for bot\NewsExportImport\logs"

New-Item -ItemType Directory -Path $AutoDir -Force | Out-Null
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

@"
`$Python = "$Python"
`$Dashboard = "$Dashboard"
`$LogDir = "$LogDir"

New-Item -ItemType Directory -Path `$LogDir -Force | Out-Null

cd `$Dashboard

& `$Python -m streamlit run dashboard.py --server.address 0.0.0.0 --server.port 8501 --server.headless true --client.toolbarMode minimal --browser.gatherUsageStats false *> "`$LogDir\website_server.log"
"@ | Set-Content -Path "$AutoDir\start_website_24x7_lan.ps1" -Encoding UTF8

@"
param(
    [string]`$Slot = "morning",
    [switch]`$Force
)

`$Python = "$Python"
`$NewsBot = "$NewsBot"
`$LogDir = "$LogDir"

New-Item -ItemType Directory -Path `$LogDir -Force | Out-Null

cd `$NewsBot

if (Test-Path "newsbot_running.lock") {
    Remove-Item "newsbot_running.lock" -Force -ErrorAction SilentlyContinue
}

`$stamp = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"
`$log = Join-Path `$LogDir "server_`$Slot`_`$stamp.log"

& `$Python newsbot.py --once *> `$log

if (Test-Path "generate_local_pdf_from_db.py") {
    & `$Python generate_local_pdf_from_db.py --slot `$Slot >> `$log 2>&1
}

if (Test-Path "notify_news_ready.py") {
    & `$Python notify_news_ready.py >> `$log 2>&1
}

Write-Host "Newsbot completed. Log:"
Write-Host `$log
"@ | Set-Content -Path "$AutoDir\run_news_slot_no_admin.ps1" -Encoding UTF8

@"
`$AutoDir = "C:\MEPZ_Auto"
`$LogDir = "$LogDir"

New-Item -ItemType Directory -Path `$LogDir -Force | Out-Null

while (`$true) {
    `$now = Get-Date
    `$hour = [int]`$now.ToString("HH")

    if (`$hour -ge 8 -and `$hour -lt 12) {
        powershell.exe -NoProfile -ExecutionPolicy Bypass -File "`$AutoDir\run_news_slot_no_admin.ps1" -Slot morning
    }

    if (`$hour -ge 15 -and `$hour -lt 16) {
        powershell.exe -NoProfile -ExecutionPolicy Bypass -File "`$AutoDir\run_news_slot_no_admin.ps1" -Slot afternoon
    }

    Start-Sleep -Seconds 300
}
"@ | Set-Content -Path "$AutoDir\start_newsbot_timer_24x7.ps1" -Encoding UTF8

@"
`$AutoDir = "C:\MEPZ_Auto"

`$timerRunning = Get-CimInstance Win32_Process | Where-Object {
    `$_.CommandLine -like "*start_newsbot_timer_24x7.ps1*"
}

if (-not `$timerRunning) {
    Start-Process -FilePath "powershell.exe" -ArgumentList '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "C:\MEPZ_Auto\start_newsbot_timer_24x7.ps1"' -WindowStyle Hidden
}

`$websiteRunning = Get-CimInstance Win32_Process | Where-Object {
    `$_.CommandLine -like "*streamlit*" -or `$_.CommandLine -like "*dashboard.py*"
}

if (-not `$websiteRunning) {
    Start-Process -FilePath "powershell.exe" -ArgumentList '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "C:\MEPZ_Auto\start_website_24x7_lan.ps1"' -WindowStyle Hidden
}
"@ | Set-Content -Path "$AutoDir\start_mepz_24x7_all.ps1" -Encoding UTF8

@"
Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File ""C:\MEPZ_Auto\start_mepz_24x7_all.ps1""", 0, False
"@ | Set-Content -Path "$AutoDir\start_mepz_24x7_all.vbs" -Encoding ASCII

Write-Host ""
Write-Host "SERVER STARTUP FILES CREATED SUCCESSFULLY"
Write-Host "Now run:"
Write-Host 'wscript "C:\MEPZ_Auto\start_mepz_24x7_all.vbs"'

