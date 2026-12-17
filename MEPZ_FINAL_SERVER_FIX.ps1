$Root = "E:\Python project for bot"
$NewsBot = "E:\Python project for bot\NewsExportImport"
$Dashboard = "E:\Python project for bot\MEPZDashboard"
$Python = "E:\Python\Python314\python.exe"
$AutoDir = "C:\MEPZ_Auto"

New-Item -ItemType Directory -Path $AutoDir -Force | Out-Null
New-Item -ItemType Directory -Path "$NewsBot\logs" -Force | Out-Null
New-Item -ItemType Directory -Path "$NewsBot\NewsBotOutput" -Force | Out-Null

Write-Host "Stopping old website/timer processes..."
Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -like "*streamlit*" -or
    $_.CommandLine -like "*dashboard.py*" -or
    $_.CommandLine -like "*website_newsbot_watcher.py*" -or
    $_.CommandLine -like "*mepz_newsbot_timer.ps1*"
} | ForEach-Object {
    Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
}

# ------------------------------------------------------------
# 1. Remove orange floating search popup icon from dashboard.py
# ------------------------------------------------------------
$RemoveIconPy = "$AutoDir\remove_orange_search_icon.py"

@'
from pathlib import Path
import re

path = Path(r"E:\Python project for bot\MEPZDashboard\dashboard.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_orange_search_icon_removed.py")
backup.write_text(text, encoding="utf-8")

# Remove function calls likely creating floating search icon
bad_call_patterns = [
    r"render_floating_tools\s*\(\s*\)",
    r"render_floating_search\s*\(\s*\)",
    r"floating_search\s*\(\s*\)",
    r"show_floating_search\s*\(\s*\)",
    r"search_fab\s*\(\s*\)",
    r"render_search_fab\s*\(\s*\)",
]

for pat in bad_call_patterns:
    text = re.sub(pat, "# floating search icon removed", text, flags=re.IGNORECASE)

# Remove st.markdown/component HTML blocks that create floating search popup
def remove_bad_blocks(source):
    pattern = re.compile(
        r'(st\.markdown|components\.html|st\.components\.v1\.html)\(\s*(?P<quote>"""|\'\'\')(?P<body>.*?)(?P=quote)\s*(,\s*unsafe_allow_html\s*=\s*True)?\s*\)',
        re.DOTALL | re.IGNORECASE
    )

    def repl(m):
        body = m.group("body")
        low = body.lower()

        bad = False
        if "ðŸ”" in body:
            bad = True
        if "floating" in low and "search" in low:
            bad = True
        if "search-fab" in low or "search_fab" in low:
            bad = True
        if "position: fixed" in low and ("search" in low or "right" in low or "bottom" in low):
            bad = True
        if "position:fixed" in low and ("search" in low or "right" in low or "bottom" in low):
            bad = True
        if "border-radius: 50%" in low and ("search" in low or "position" in low):
            bad = True
        if "#d9a441" in low and "position" in low and "fixed" in low:
            bad = True

        if bad:
            return "\n# removed orange floating search popup block\n"

        return m.group(0)

    return pattern.sub(repl, source)

text = remove_bad_blocks(text)

# Add final CSS kill switch after st.set_page_config
css = r'''
# ---------- MEPZ FORCE REMOVE ORANGE FLOATING SEARCH ICON ----------
st.markdown("""
<style>
/* Remove orange floating search popup and right-side white floating panel */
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

/* Kill any fixed right/bottom popup button */
div[style*="position: fixed"][style*="right"],
div[style*="position:fixed"][style*="right"],
div[style*="position: fixed"][style*="bottom"],
div[style*="position:fixed"][style*="bottom"],
button[style*="position: fixed"],
button[style*="position:fixed"],
a[style*="position: fixed"],
a[style*="position:fixed"] {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
    width: 0 !important;
    height: 0 !important;
    overflow: hidden !important;
}

/* Hide Streamlit deploy/header toolbar also */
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
}

.block-container {
    padding-top: 1rem !important;
}
</style>
""", unsafe_allow_html=True)
# ---------- END MEPZ FORCE REMOVE ORANGE FLOATING SEARCH ICON ----------
'''

text = re.sub(
    r'\n?# ---------- MEPZ FORCE REMOVE ORANGE FLOATING SEARCH ICON ----------.*?# ---------- END MEPZ FORCE REMOVE ORANGE FLOATING SEARCH ICON ----------\n?',
    '\n',
    text,
    flags=re.DOTALL
)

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

text = insert_after_set_page_config(text, css)
path.write_text(text, encoding="utf-8")

print("Orange floating search popup removed.")
print("Backup:", backup)
'@ | Set-Content -Path $RemoveIconPy -Encoding UTF8

& $Python $RemoveIconPy
& $Python -m py_compile "$Dashboard\dashboard.py"

# ------------------------------------------------------------
# 2. Formal Teams notification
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
# 3. Stable hidden website starter
# ------------------------------------------------------------
$WebsiteStarter = @'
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

Set-Content -Path "$AutoDir\start_website_hidden.ps1" -Value $WebsiteStarter -Encoding UTF8

# ------------------------------------------------------------
# 4. Stable newsbot slot runner independent of website terminal
# ------------------------------------------------------------
$SlotRunner = @'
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
$RunLog = Join-Path $LogDir "$Slot`_scheduled_$today.log"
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

Write-RunLog "MEPZ NewsBot $Slot slot started."

if (!(In-Window $Slot)) {
    Write-RunLog "$Slot skipped. Outside allowed time window."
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
        Write-RunLog "Another newsbot run is active. Exiting."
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

Set-Content -Path "$AutoDir\run_news_slot_stable.ps1" -Value $SlotRunner -Encoding UTF8

# ------------------------------------------------------------
# 5. Register scheduled tasks
# ------------------------------------------------------------
Write-Host "Creating Windows scheduled tasks..."

$WebsiteAction = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "C:\MEPZ_Auto\start_website_hidden.ps1"'

$WebsiteTrigger = New-ScheduledTaskTrigger -AtLogOn
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew

Register-ScheduledTask `
    -TaskName "MEPZ Website Auto Start" `
    -Action $WebsiteAction `
    -Trigger $WebsiteTrigger `
    -Settings $Settings `
    -Description "Starts MEPZ Streamlit website hidden at Windows logon" `
    -Force

$MorningAction = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "C:\MEPZ_Auto\run_news_slot_stable.ps1" -Slot morning'

$MorningTrigger = New-ScheduledTaskTrigger -Daily -At 8:00AM

Register-ScheduledTask `
    -TaskName "MEPZ NewsBot Morning Stable" `
    -Action $MorningAction `
    -Trigger $MorningTrigger `
    -Settings $Settings `
    -Description "Runs MEPZ NewsBot morning slot at 8 AM" `
    -Force

$AfternoonAction = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "C:\MEPZ_Auto\run_news_slot_stable.ps1" -Slot afternoon'

$AfternoonTrigger = New-ScheduledTaskTrigger -Daily -At 3:00PM

Register-ScheduledTask `
    -TaskName "MEPZ NewsBot Afternoon Stable" `
    -Action $AfternoonAction `
    -Trigger $AfternoonTrigger `
    -Settings $Settings `
    -Description "Runs MEPZ NewsBot afternoon slot at 3 PM" `
    -Force

# ------------------------------------------------------------
# 6. Start website now
# ------------------------------------------------------------
Start-ScheduledTask -TaskName "MEPZ Website Auto Start"

Write-Host ""
Write-Host "FINAL SERVER FIX COMPLETED."
Write-Host "Website task: MEPZ Website Auto Start"
Write-Host "Morning task: MEPZ NewsBot Morning Stable"
Write-Host "Afternoon task: MEPZ NewsBot Afternoon Stable"
Write-Host ""
Write-Host "Open http://localhost:8501 and press Ctrl+Shift+R"


