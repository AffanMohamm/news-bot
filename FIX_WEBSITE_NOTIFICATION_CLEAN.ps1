$NewsBot = "E:\Python project for bot\NewsExportImport"
$Dashboard = "E:\Python project for bot\MEPZDashboard"
$Python = "E:\Python\Python314\python.exe"

New-Item -ItemType Directory -Path "$NewsBot\data" -Force | Out-Null
New-Item -ItemType Directory -Path "$NewsBot\logs" -Force | Out-Null

# Backup old Teams notification file
Copy-Item "$NewsBot\notify_news_ready.py" "$NewsBot\notify_news_ready.before_local_notification.py" -Force -ErrorAction SilentlyContinue

# 1. Overwrite notify_news_ready.py - NO TEAMS WEBHOOK
@'
from pathlib import Path
from datetime import datetime
import sqlite3
import json

BASE = Path(r"E:\Python project for bot\NewsExportImport")
DB_PATH = BASE / "data" / "trade_news.db"
PDF_DIR = BASE / "NewsBotOutput"
NOTIFICATION_FILE = BASE / "data" / "website_notifications.json"
QUALITY_LOG = BASE / "pdf_duplicate_removed_log.txt"

NOTIFICATION_FILE.parent.mkdir(parents=True, exist_ok=True)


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

        tables = [r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        if "articles" not in tables:
            conn.close()
            return "Not available"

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
    selected = "Not available"
    duplicates = 0
    incomplete = 0

    if QUALITY_LOG.exists():
        try:
            text = QUALITY_LOG.read_text(encoding="utf-8", errors="ignore")

            for line in text.splitlines():
                if line.startswith("Selected complete unique news count"):
                    selected = line.split(":", 1)[-1].strip()

                if "| Reason:" in line and "missing" in line.lower():
                    incomplete += 1
                elif "| Reason:" in line:
                    duplicates += 1
        except Exception:
            pass

    return {
        "selected_count": selected,
        "duplicates_removed": duplicates,
        "incomplete_skipped": incomplete,
    }


def slot_name():
    hour = datetime.now().hour

    if 8 <= hour < 12:
        return "Morning Slot"

    if 15 <= hour < 16:
        return "Afternoon Slot"

    return "Manual / Off-slot Run"


def load_notifications():
    if not NOTIFICATION_FILE.exists():
        return []

    try:
        data = json.loads(NOTIFICATION_FILE.read_text(encoding="utf-8", errors="ignore"))
        if isinstance(data, list):
            return data
    except Exception:
        pass

    return []


def save_notification(notification):
    notifications = load_notifications()
    notifications.insert(0, notification)
    notifications = notifications[:30]

    NOTIFICATION_FILE.write_text(
        json.dumps(notifications, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def main():
    pdf = latest_pdf()
    quality = quality_summary()

    notification = {
        "id": datetime.now().strftime("%Y%m%d%H%M%S"),
        "title": "MEPZ Trade Intelligence Update Completed",
        "status": "success",
        "date_time": datetime.now().strftime("%d %B %Y, %I:%M %p"),
        "slot": slot_name(),
        "database_records_today": count_today_articles(),
        "latest_pdf": pdf.name if pdf else "PDF report not available",
        "quality": quality,
        "message": "The latest MEPZ Trade Intelligence update has been completed. The PDF report has been prepared with complete news only, and duplicate or repetitive stories have been filtered."
    }

    save_notification(notification)

    print("Website notification saved successfully.")
    print("No Teams webhook used.")
    print("Notification file:")
    print(NOTIFICATION_FILE)
    print("Latest PDF:")
    print(notification["latest_pdf"])


if __name__ == "__main__":
    main()
'@ | Set-Content -Path "$NewsBot\notify_news_ready.py" -Encoding UTF8

# 2. Create notification_widget.py inside dashboard folder
@'
from pathlib import Path
import json
import html
import streamlit as st

NOTIFICATION_FILE = Path(r"E:\Python project for bot\NewsExportImport\data\website_notifications.json")


def _load_notifications():
    try:
        if NOTIFICATION_FILE.exists():
            data = json.loads(NOTIFICATION_FILE.read_text(encoding="utf-8", errors="ignore"))
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []


def show_mepz_notification_box():
    notifications = _load_notifications()

    st.markdown("""
    <style>
    .mepz-notification-box {
        border: 1.5px solid #d9a441;
        border-left: 7px solid #12355B;
        border-radius: 14px;
        background: #ffffff;
        padding: 16px 18px;
        margin: 10px 0 18px 0;
        box-shadow: 0 4px 14px rgba(18, 53, 91, 0.10);
    }
    .mepz-notification-title {
        color: #12355B;
        font-size: 1.05rem;
        font-weight: 800;
        margin-bottom: 6px;
    }
    .mepz-notification-meta {
        color: #333333;
        font-size: 0.88rem;
        line-height: 1.45;
    }
    .mepz-notification-success {
        display: inline-block;
        background: #e8f5e9;
        color: #1b5e20;
        border: 1px solid #a5d6a7;
        border-radius: 999px;
        padding: 3px 10px;
        font-weight: 700;
        font-size: 0.78rem;
        margin-bottom: 7px;
    }
    </style>
    """, unsafe_allow_html=True)

    st.markdown("### Notification Centre")

    if not notifications:
        st.info("No website notifications yet. After the newsbot runs, updates will appear here automatically.")
        return

    latest = notifications[0]
    quality = latest.get("quality", {})

    title = html.escape(str(latest.get("title", "MEPZ Trade Intelligence Update")))
    date_time = html.escape(str(latest.get("date_time", "Not available")))
    slot = html.escape(str(latest.get("slot", "Not available")))
    records = html.escape(str(latest.get("database_records_today", "Not available")))
    pdf = html.escape(str(latest.get("latest_pdf", "Not available")))
    selected = html.escape(str(quality.get("selected_count", "Not available")))
    duplicates = html.escape(str(quality.get("duplicates_removed", "Not available")))
    incomplete = html.escape(str(quality.get("incomplete_skipped", "Not available")))
    message = html.escape(str(latest.get("message", "")))

    st.markdown(
        f"""
        <div class="mepz-notification-box">
            <div class="mepz-notification-success">SUCCESS</div>
            <div class="mepz-notification-title">{title}</div>
            <div class="mepz-notification-meta">
                <b>Date and Time:</b> {date_time}<br>
                <b>Run Slot:</b> {slot}<br>
                <b>Database Records Today:</b> {records}<br>
                <b>Latest PDF:</b> {pdf}<br>
                <b>Selected Complete News:</b> {selected}<br>
                <b>Duplicate/Repetitive Stories Removed:</b> {duplicates}<br>
                <b>Incomplete/Title-only Items Skipped:</b> {incomplete}<br><br>
                {message}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("View previous notifications"):
        for item in notifications[1:10]:
            q = item.get("quality", {})
            st.markdown(
                f"""
                **{item.get("title", "MEPZ Trade Intelligence Update")}**  
                Date: {item.get("date_time", "Not available")}  
                Slot: {item.get("slot", "Not available")}  
                PDF: {item.get("latest_pdf", "Not available")}  
                Selected News: {q.get("selected_count", "Not available")}  
                Duplicates Removed: {q.get("duplicates_removed", "Not available")}
                """
            )
            st.divider()
'@ | Set-Content -Path "$Dashboard\notification_widget.py" -Encoding UTF8

# 3. Patch dashboard.py to import and show notification box
$DashboardFile = "$Dashboard\dashboard.py"
Copy-Item $DashboardFile "$Dashboard\dashboard.before_notification_widget.py" -Force -ErrorAction SilentlyContinue

$content = Get-Content $DashboardFile -Raw

if ($content -notmatch "from notification_widget import show_mepz_notification_box") {
    $content = $content.Replace(
        "import streamlit as st",
        "import streamlit as st`r`nfrom notification_widget import show_mepz_notification_box"
    )
}

if ($content -notmatch "show_mepz_notification_box\(\)") {
    $needle = "init_db()"
    $idx = $content.IndexOf($needle)

    if ($idx -ge 0) {
        $insertAt = $idx + $needle.Length
        $content = $content.Insert($insertAt, "`r`nshow_mepz_notification_box()")
    } else {
        $content = $content + "`r`nshow_mepz_notification_box()`r`n"
    }
}

Set-Content -Path $DashboardFile -Value $content -Encoding UTF8

# 4. Compile
& $Python -m py_compile "$NewsBot\notify_news_ready.py"
& $Python -m py_compile "$Dashboard\notification_widget.py"
& $Python -m py_compile "$Dashboard\dashboard.py"

Write-Host ""
Write-Host "CLEAN WEBSITE NOTIFICATION FIX COMPLETED."
Write-Host "notify_news_ready.py no longer uses Teams."


