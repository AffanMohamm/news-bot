$Root = "E:\Python project for bot"
$NewsBot = "E:\Python project for bot\NewsExportImport"
$Dashboard = "E:\Python project for bot\MEPZDashboard"
$Python = "E:\Python\Python314\python.exe"
$AutoDir = "C:\MEPZ_Auto"

New-Item -ItemType Directory -Path $AutoDir -Force | Out-Null
New-Item -ItemType Directory -Path "$NewsBot\logs" -Force | Out-Null
New-Item -ItemType Directory -Path "$NewsBot\slot_state" -Force | Out-Null
New-Item -ItemType Directory -Path "$NewsBot\NewsBotOutput" -Force | Out-Null

Write-Host "Stopping old website/timer processes..."
Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -like "*streamlit*" -or
    $_.CommandLine -like "*dashboard.py*" -or
    $_.CommandLine -like "*mepz_user_timer.ps1*" -or
    $_.CommandLine -like "*mepz_newsbot_timer.ps1*" -or
    $_.CommandLine -like "*website_newsbot_watcher.py*"
} | ForEach-Object {
    Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
}

# ------------------------------------------------------------
# 1. Recover dashboard.py if syntax error exists, then hide popup
# ------------------------------------------------------------
$RecoverPy = "$AutoDir\recover_dashboard_hide_popup.py"

@'
from pathlib import Path
import subprocess
import re
import sys

PYTHON = r"E:\Python\Python314\python.exe"
dashboard = Path(r"E:\Python project for bot\MEPZDashboard\dashboard.py")
dash_dir = dashboard.parent

def compiles(path):
    result = subprocess.run(
        [PYTHON, "-m", "py_compile", str(path)],
        capture_output=True,
        text=True,
    )
    return result.returncode == 0, (result.stdout or "") + (result.stderr or "")

ok, out = compiles(dashboard)

if not ok:
    print("dashboard.py has syntax error. Searching backup...")
    candidates = sorted(
        dash_dir.glob("dashboard.before*.py"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )

    restored = False

    for candidate in candidates:
        good, msg = compiles(candidate)
        if good:
            dashboard.write_text(candidate.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")
            print("Restored working dashboard backup:")
            print(candidate)
            restored = True
            break

    if not restored:
        print("No working dashboard backup found.")
        print(out)
        sys.exit(1)

text = dashboard.read_text(encoding="utf-8", errors="ignore")
backup = dashboard.with_suffix(".before_no_admin_popup_fix.py")
backup.write_text(text, encoding="utf-8")

# Comment out known floating search function calls, but keep function definitions safe.
bad_calls = [
    "render_floating_tools",
    "render_floating_search",
    "floating_search",
    "show_floating_search",
    "search_fab",
    "render_search_fab",
]

new_lines = []
for line in text.splitlines():
    stripped = line.strip()
    lower = stripped.lower()

    should_remove = False

    for name in bad_calls:
        if re.search(r"\b" + re.escape(name) + r"\s*\(", stripped, flags=re.IGNORECASE):
            if not stripped.startswith("def "):
                should_remove = True
                break

    if should_remove:
        new_lines.append("# removed orange floating search popup call")
    else:
        new_lines.append(line)

text = "\n".join(new_lines)

# Remove previous same block if present
text = re.sub(
    r'\n?# ---------- MEPZ NO ADMIN HIDE POPUP TOOLBAR ----------.*?# ---------- END MEPZ NO ADMIN HIDE POPUP TOOLBAR ----------\n?',
    '\n',
    text,
    flags=re.DOTALL,
)

css_block = r'''
# ---------- MEPZ NO ADMIN HIDE POPUP TOOLBAR ----------
st.markdown("""
<style>
/* Hide orange floating search popup icon */
.mepz-floating-search,
.mepz-search-fab,
.floating-search,
.floating-tools,
.search-float,
.search-fab,
.fab-search,
#floating-search,
#floating-tools,
#search-fab,
[class*="floating"][class*="search"],
[class*="search"][class*="floating"],
[class*="search"][class*="fab"],
[class*="fab"][class*="search"],
[id*="floating"][id*="search"],
[id*="search"][id*="fab"] {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
    width: 0 !important;
    height: 0 !important;
    overflow: hidden !important;
}

/* Hide fixed right/bottom popup buttons */
div[style*="position: fixed"][style*="right"],
div[style*="position:fixed"][style*="right"],
div[style*="position: fixed"][style*="bottom"],
div[style*="position:fixed"][style*="bottom"],
button[style*="position: fixed"],
button[style*="position:fixed"],
a[style*="position: fixed"],
a[style*="position:fixed"],
iframe[style*="position: fixed"],
iframe[style*="position:fixed"] {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
}

/* Hide Streamlit deploy/top toolbar */
header[data-testid="stHeader"],
[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"],
[data-testid="stAppDeployButton"],
#MainMenu,
footer {
    display: none !important;
    visibility: hidden !important;
    height: 0 !important;
    min-height: 0 !important;
    max-height: 0 !important;
    opacity: 0 !important;
}

.block-container {
    padding-top: 1rem !important;
}
</style>
""", unsafe_allow_html=True)
# ---------- END MEPZ NO ADMIN HIDE POPUP TOOLBAR ----------
'''

def insert_after_set_page_config(source, block):
    marker = "st.set_page_config("
    start = source.find(marker)

    if start == -1:
        imp = "import streamlit as st"
        if imp in source:
            return source.replace(imp, imp + "\n\n" + block, 1)
        return block + "\n\n" + source

    depth = 0
    end = None

    for i in range(start, len(source)):
        if source[i] == "(":
            depth += 1
        elif source[i] == ")":
            depth -= 1
            if depth == 0:
                end = i + 1
                break

    if end is None:
        return source + "\n\n" + block

    return source[:end] + "\n\n" + block + "\n" + source[end:]

text = insert_after_set_page_config(text, css_block)
dashboard.write_text(text, encoding="utf-8")

ok, out = compiles(dashboard)
if not ok:
    dashboard.write_text(backup.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")
    print("Patch caused syntax error, restored backup.")
    print(out)
    sys.exit(1)

print("dashboard.py recovered and popup/toolbar hide applied.")
print("Backup saved:")
print(backup)
'@ | Set-Content -Path $RecoverPy -Encoding UTF8

& $Python $RecoverPy

if ($LASTEXITCODE -ne 0) {
    Write-Host "Dashboard recovery failed. Stop here and send the error above."
    exit 1
}

# ------------------------------------------------------------
# 2. Streamlit config
# ------------------------------------------------------------
New-Item -ItemType Directory -Path "$Dashboard\.streamlit" -Force | Out-Null
New-Item -ItemType Directory -Path "$env:USERPROFILE\.streamlit" -Force | Out-Null

$Config = @'
[client]
toolbarMode = "minimal"
showErrorDetails = "none"

[browser]
gatherUsageStats = false

[server]
headless = true
'@

Set-Content -Path "$Dashboard\.streamlit\config.toml" -Value $Config -Encoding UTF8
Set-Content -Path "$env:USERPROFILE\.streamlit\config.toml" -Value $Config -Encoding UTF8

# ------------------------------------------------------------
# 3. Formal notification script
# ------------------------------------------------------------
$NotifyCode = @'
from pathlib import Path
from datetime import datetime
import sqlite3
import requests

BASE = Path(r"E:\Python project for bot\NewsExportImport")
DB_PATH = BASE / "data" / "trade_news.db"
PDF_DIR = BASE / "NewsBotOutput"
WEBHOOK_FILE = BASE / "teams_webhook.txt"
DASHBOARD_LINK_FILE = BASE / "dashboard_link.txt"
LOG_FILE = BASE / "pdf_duplicate_removed_log.txt"


def read_text(path, default=""):
    try:
        if path.exists():
            return path.read_text(encoding="utf-8", errors="ignore").strip()
    except Exception:
        pass
    return default


def latest_pdf():
    try:
        files = list(PDF_DIR.glob("*.pdf"))
        if not files:
            return None
        return max(files, key=lambda p: p.stat().st_mtime)
    except Exception:
        return None


def count_today_articles():
    if not DB_PATH.exists():
        return "Not available"

    today = datetime.now().strftime("%Y-%m-%d")

    try:
        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row
        columns = [r["name"] for r in conn.execute("PRAGMA table_info(articles)").fetchall()]

        date_cols = [
            c for c in columns
            if c.lower() in ["date", "published", "published_at", "published_date", "created_at", "saved_at", "timestamp", "run_date"]
        ]

        if date_cols:
            where = " OR ".join([f"{c} LIKE ?" for c in date_cols])
            params = [f"%{today}%" for _ in date_cols]
            row = conn.execute(f"SELECT COUNT(*) AS c FROM articles WHERE {where}", params).fetchone()
        else:
            row = conn.execute("SELECT COUNT(*) AS c FROM articles").fetchone()

        conn.close()
        return row["c"]

    except Exception:
        return "Not available"


def quality_summary():
    if not LOG_FILE.exists():
        return "PDF quality log not available."

    try:
        text = LOG_FILE.read_text(encoding="utf-8", errors="ignore")
        selected = "Selected complete unique news count: Not available"
        duplicates = 0
        incomplete = 0

        for line in text.splitlines():
            if line.startswith("Selected complete unique news count"):
                selected = line.strip()
            elif "| Reason:" in line and "missing" in line.lower():
                incomplete += 1
            elif "| Reason:" in line:
                duplicates += 1

        return f"{selected}\nDuplicate/repetitive stories removed: {duplicates}\nIncomplete/title-only items skipped: {incomplete}"

    except Exception:
        return "PDF quality summary not available."


def slot_name():
    hour = datetime.now().hour
    if 8 <= hour < 12:
        return "Morning Slot"
    if 15 <= hour < 16:
        return "Afternoon Slot"
    return "Manual / Off-slot Run"


def main():
    webhook = read_text(WEBHOOK_FILE)

    if not webhook:
        print("ERROR: teams_webhook.txt is missing or empty.")
        return

    dashboard = read_text(DASHBOARD_LINK_FILE, "http://localhost:8501")
    pdf = latest_pdf()
    pdf_name = pdf.name if pdf else "PDF report not available"

    now_text = datetime.now().strftime("%d %B %Y, %I:%M %p")

    message = f"""MEPZ Trade Intelligence Update

The MEPZ Trade Intelligence update has been completed successfully.

Date and Time: {now_text}
Run Slot: {slot_name()}
Database Records for Today: {count_today_articles()}
Latest PDF Report: {pdf_name}

Quality Control Summary:
{quality_summary()}

Dashboard Link:
{dashboard}

Local PDF Folder:
{PDF_DIR}

This is an automated official update from the MEPZ Trade Intelligence News Bot."""

    try:
        response = requests.post(webhook, json={"text": message}, timeout=30)
        print("Teams response status:", response.status_code)
        if response.status_code >= 300:
            print("Teams response text:", response.text[:1000])
        else:
            print("Formal Teams notification sent successfully.")
    except Exception as e:
        print("ERROR: Teams notification failed:", e)


if __name__ == "__main__":
    main()
'@

Set-Content -Path "$NewsBot\notify_news_ready.py" -Value $NotifyCode -Encoding UTF8
& $Python -m py_compile "$NewsBot\notify_news_ready.py"

# ------------------------------------------------------------
# 4. No-admin newsbot slot runner
# ------------------------------------------------------------
$Runner = @'
param(
    [ValidateSet("morning","afternoon")]
    [string]$Slot = "morning",

    [switch]$Force
)

$Base = "E:\Python project for bot\NewsExportImport"
$Python = "E:\Python\Python314\python.exe"
$LogDir = Join-Path $Base "logs"
$StateDir = Join-Path $Base "slot_state"
$LockFile = Join-Path $Base "newsbot_running.lock"

New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
New-Item -ItemType Directory -Path $StateDir -Force | Out-Null

$today = Get-Date -Format "yyyy-MM-dd"
$RunLog = Join-Path $LogDir "$Slot`_no_admin_$today.log"
$DoneFile = Join-Path $StateDir "$Slot`_$today.done"

function Write-RunLog($Msg) {
    Add-Content -Path $RunLog -Value "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $Msg" -Encoding UTF8
}

function In-Window($SlotName) {
    $h = (Get-Date).Hour
    if ($Force) { return $true }
    if ($SlotName -eq "morning") { return ($h -ge 8 -and $h -lt 12) }
    if ($SlotName -eq "afternoon") { return ($h -ge 15 -and $h -lt 16) }
    return $false
}

function Run-Python($Name, $Args) {
    $script = Join-Path $Base $Args[0]
    if (!(Test-Path $script)) {
        Write-RunLog "SKIPPED missing: $Name"
        return
    }

    Write-RunLog "RUNNING: $Name"
    Set-Location $Base

    $env:PYTHONUTF8 = "1"
    $env:PYTHONIOENCODING = "utf-8"

    & $Python @Args 2>&1 | ForEach-Object {
        Add-Content -Path $RunLog -Value $_ -Encoding UTF8
    }

    Write-RunLog "FINISHED: $Name | ExitCode=$LASTEXITCODE"
}

Write-RunLog "MEPZ NewsBot $Slot slot check started."

if (!(In-Window $Slot)) {
    Write-RunLog "$Slot skipped. Outside time window."
    exit 0
}

if ((Test-Path $DoneFile) -and !$Force) {
    Write-RunLog "$Slot already completed today."
    exit 0
}

if (Test-Path $LockFile) {
    $age = (Get-Date) - (Get-Item $LockFile).LastWriteTime
    if ($age.TotalHours -gt 3) {
        Remove-Item $LockFile -Force -ErrorAction SilentlyContinue
        Write-RunLog "Removed stale lock file."
    } else {
        Write-RunLog "Another run active. Exiting."
        exit 0
    }
}

Set-Content -Path $LockFile -Value "$Slot started at $(Get-Date)" -Encoding UTF8

try {
    Run-Python "newsbot.py" @("newsbot.py", "--once")
    Run-Python "desk_collector.py" @("desk_collector.py")
    Run-Python "central_sez_month_collector.py" @("central_sez_month_collector.py")
    Run-Python "official_central_sez_site_collector.py" @("official_central_sez_site_collector.py")
    Run-Python "clean_duplicate_news.py" @("clean_duplicate_news.py")

    if ($Slot -eq "morning") {
        Run-Python "generate_local_pdf_from_db.py" @("generate_local_pdf_from_db.py", "--slot", "morning")
    } else {
        Run-Python "generate_local_pdf_from_db.py" @("generate_local_pdf_from_db.py", "--slot", "evening")
    }

    Run-Python "notify_news_ready.py" @("notify_news_ready.py")

    Set-Content -Path $DoneFile -Value "$Slot completed at $(Get-Date)" -Encoding UTF8
    Write-RunLog "MEPZ NewsBot $Slot slot completed."
}
finally {
    Remove-Item $LockFile -Force -ErrorAction SilentlyContinue
}
'@

Set-Content -Path "$AutoDir\run_news_slot_no_admin.ps1" -Value $Runner -Encoding UTF8

# ------------------------------------------------------------
# 5. Hidden timer loop, no Task Scheduler
# ------------------------------------------------------------
$Timer = @'
$AutoDir = "C:\MEPZ_Auto"
$LogDir = "E:\Python project for bot\NewsExportImport\logs"
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

$TimerLog = Join-Path $LogDir "mepz_user_timer.log"
Add-Content -Path $TimerLog -Value "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] No-admin timer started. Morning 8-12, Afternoon 3-4." -Encoding UTF8

while ($true) {
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$AutoDir\run_news_slot_no_admin.ps1" -Slot morning
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$AutoDir\run_news_slot_no_admin.ps1" -Slot afternoon
    Start-Sleep -Seconds 300
}
'@

Set-Content -Path "$AutoDir\mepz_user_timer.ps1" -Value $Timer -Encoding UTF8

# ------------------------------------------------------------
# 6. Hidden website starter, no terminal needed
# ------------------------------------------------------------
$Website = @'
$Python = "E:\Python\Python314\python.exe"
$DashboardDir = "E:\Python project for bot\MEPZDashboard"
$LogDir = "E:\Python project for bot\NewsExportImport\logs"

New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

$env:STREAMLIT_CLIENT_TOOLBAR_MODE = "minimal"
$env:STREAMLIT_BROWSER_GATHER_USAGE_STATS = "false"
$env:STREAMLIT_SERVER_HEADLESS = "true"

Set-Location $DashboardDir

& $Python -m streamlit run dashboard.py `
    --server.address 0.0.0.0 `
    --server.port 8501 `
    --client.toolbarMode minimal `
    --browser.gatherUsageStats false `
    --server.headless true `
    *> "$LogDir\website_streamlit.log"
'@

Set-Content -Path "$AutoDir\start_website_no_admin.ps1" -Value $Website -Encoding UTF8

$AllStarter = @'
$timerRunning = Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -like "*mepz_user_timer.ps1*"
}

if (-not $timerRunning) {
    Start-Process -FilePath "powershell.exe" -ArgumentList '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "C:\MEPZ_Auto\mepz_user_timer.ps1"' -WindowStyle Hidden
}

$websiteRunning = Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -like "*streamlit*" -or $_.CommandLine -like "*dashboard.py*"
}

if (-not $websiteRunning) {
    Start-Process -FilePath "powershell.exe" -ArgumentList '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "C:\MEPZ_Auto\start_website_no_admin.ps1"' -WindowStyle Hidden
}
'@

Set-Content -Path "$AutoDir\start_mepz_no_admin_all.ps1" -Value $AllStarter -Encoding UTF8

$Vbs = @'
Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File ""C:\MEPZ_Auto\start_mepz_no_admin_all.ps1""", 0, False
'@

Set-Content -Path "$AutoDir\start_mepz_no_admin_all.vbs" -Value $Vbs -Encoding ASCII

# Current-user startup folder, no admin needed
$Startup = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup"
Copy-Item "$AutoDir\start_mepz_no_admin_all.vbs" "$Startup\start_mepz_no_admin_all.vbs" -Force

# Compile important files
& $Python -m py_compile "$Dashboard\dashboard.py"
& $Python -m py_compile "$NewsBot\notify_news_ready.py"
& $Python -m py_compile "$NewsBot\generate_local_pdf_from_db.py"

# Start now
wscript.exe "C:\MEPZ_Auto\start_mepz_no_admin_all.vbs"

Write-Host ""
Write-Host "NO-ADMIN RECOVERY COMPLETED."
Write-Host "Website and timer started hidden."
Write-Host "Startup added for current user."
Write-Host ""
Write-Host "Open: http://localhost:8501"
Write-Host "Press Ctrl+Shift+R"


