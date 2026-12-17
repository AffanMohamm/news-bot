$ProjectRoot = "E:\Python project for bot"
$DashboardDir = "E:\Python project for bot\MEPZDashboard"
$AutoDir = "C:\MEPZ_Auto"
$Python = "E:\Python\Python314\python.exe"

New-Item -ItemType Directory -Path "$DashboardDir\.streamlit" -Force | Out-Null
New-Item -ItemType Directory -Path "$ProjectRoot\.streamlit" -Force | Out-Null
New-Item -ItemType Directory -Path "$env:USERPROFILE\.streamlit" -Force | Out-Null
New-Item -ItemType Directory -Path $AutoDir -Force | Out-Null

$ConfigText = @'
[client]
toolbarMode = "minimal"
showErrorDetails = "none"

[browser]
gatherUsageStats = false

[server]
headless = true
'@

Set-Content -Path "$DashboardDir\.streamlit\config.toml" -Value $ConfigText -Encoding UTF8
Set-Content -Path "$ProjectRoot\.streamlit\config.toml" -Value $ConfigText -Encoding UTF8
Set-Content -Path "$env:USERPROFILE\.streamlit\config.toml" -Value $ConfigText -Encoding UTF8

# Update final website starter also
$StarterCode = @'
$TimerScript = "C:\MEPZ_Auto\mepz_newsbot_timer.ps1"
$Python = "E:\Python\Python314\python.exe"
$DashboardDir = "E:\Python project for bot\MEPZDashboard"

$env:STREAMLIT_CLIENT_TOOLBAR_MODE = "minimal"
$env:STREAMLIT_BROWSER_GATHER_USAGE_STATS = "false"
$env:STREAMLIT_SERVER_HEADLESS = "true"

$timerRunning = Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -like "*mepz_newsbot_timer.ps1*"
}

if (-not $timerRunning) {
    Start-Process -FilePath "powershell.exe" -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$TimerScript`"" -WindowStyle Hidden
}

Set-Location $DashboardDir

& $Python -m streamlit run dashboard.py `
    --server.address 0.0.0.0 `
    --server.port 8501 `
    --client.toolbarMode minimal `
    --browser.gatherUsageStats false `
    --server.headless true
'@

Set-Content -Path "$AutoDir\start_mepz_full_system.ps1" -Value $StarterCode -Encoding UTF8

Write-Host ""
Write-Host "Streamlit Deploy button removal settings applied."
Write-Host "Now stop old website and restart with the new command."


