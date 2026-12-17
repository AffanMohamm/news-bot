$NewsBot = "E:\Python project for bot\NewsExportImport"
$Dashboard = "E:\Python project for bot\MEPZDashboard"
$Python = "E:\Python\Python314\python.exe"
$AutoDir = "C:\MEPZ_Auto"

New-Item -ItemType Directory -Path $AutoDir -Force | Out-Null
New-Item -ItemType Directory -Path "$NewsBot\data" -Force | Out-Null
New-Item -ItemType Directory -Path "$NewsBot\logs" -Force | Out-Null

# ------------------------------------------------------------
# 1. Replace notify_news_ready.py with local website notification
# ------------------------------------------------------------
$NotifyCode = @'
from pathlib import Path
from datetime import datetime
import sqlite3
import json

BASE = Path(r"E:\Python project for bot\NewsExportImport")
DB_PATH = BASE / "data" / "trade_news.db"
PDF_DIR = BASE / "NewsBotOutput"
NOTIFICATION_FILE = BASE / "data" / "website_notifications.json"
QUALITY_LOG = BASE / "pdf_duplicate_removed_log.txt"
DASHBOARD_LINK_FILE = BASE / "dashboard_link.txt"

NOTIFICATION_FILE.parent.mkdir(parents=True, exist_ok=True)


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
            if c.lower() in [
                "date", "published", "published_at", "published_date",
                "created_at", "saved_at", "timestamp", "run_date"
            ]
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
    if not QUALITY_LOG.exists():
        return {
            "selected_count": "Not available",
            "duplicates_removed": "Not available",
            "incomplete_skipped": "Not available",
        }

    try:
        text = QUALITY_LOG.read_text(encoding="utf-8", errors="ignore")

        selected = "Not available"
        duplicate_count = 0
        incomplete_count = 0

        for line in text.splitlines():
            if line.startswith("Selected complete unique news count"):
                selected = line.split(":", 1)[-1].strip()

            if "| Reason:" in line and "missing" in line.lower():
                incomplete_count += 1
            elif "| Reason:" in line:
                duplicate_count += 1

        return {
            "selected_count": selected,
            "duplicates_removed": duplicate_count,
            "incomplete_skipped": incomplete_count,
        }

    except Exception:
        return {
            "selected_count": "Not available",
            "duplicates_removed": "Not available",
            "incomplete_skipped": "Not available",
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

    # Keep only latest 30 notifications
    notifications = notifications[:30]

    NOTIFICATION_FILE.write_text(
        json.dumps(notifications, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def main():
    pdf = latest_pdf()
    quality = quality_summary()
    dashboard = read_text(DASHBOARD_LINK_FILE, "http://localhost:8501")

    notification = {
        "id": datetime.now().strftime("%Y%m%d%H%M%S"),
        "title": "MEPZ Trade Intelligence Update Completed",
        "status": "success",
        "date_time": datetime.now().strftime("%d %B %Y, %I:%M %p"),
        "slot": slot_name(),
        "database_records_today": count_today_articles(),
        "latest_pdf": pdf.name if pdf else "PDF report not available",
        "pdf_folder": str(PDF_DIR),
        "dashboard_link": dashboard,
        "quality": quality,
        "message": (
            "The latest MEPZ Trade Intelligence update has been completed. "
            "The PDF report has been prepared with complete news only, and duplicate or repetitive stories have been filtered."
        ),
    }

    save_notification(notification)

    print("Website notification saved successfully.")
    print("Notification file:")
    print(NOTIFICATION_FILE)
    print("Latest PDF:")
    print(notification["latest_pdf"])


if __name__ == "__main__":
    main()
'@

Copy-Item "$NewsBot\notify_news_ready.py" "$NewsBot\notify_news_ready.before_website_notification.py" -Force -ErrorAction SilentlyContinue
Set-Content -Path "$NewsBot\notify_news_ready.py" -Value $NotifyCode -Encoding UTF8

# ------------------------------------------------------------
# 2. Patch dashboard.py to show notification box
# ------------------------------------------------------------
$PatchDashboardPy = "$AutoDir\patch_dashboard_notification_box.py"

@'
from pathlib import Path
import re

path = Path(r"E:\Python project for bot\MEPZDashboard\dashboard.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_notification_box.py")
backup.write_text(text, encoding="utf-8")

# Remove old version of this block if already exists
text = re.sub(
    r'\n?# ---------- MEPZ WEBSITE NOTIFICATION BOX ----------.*?# ---------- END MEPZ WEBSITE NOTIFICATION BOX ----------\n?',
    '\n',
    text,
    flags=re.DOTALL,
)

block = r'''
# ---------- MEPZ WEBSITE NOTIFICATION BOX ----------
from pathlib import Path as _MEPZ_Path
import json as _MEPZ_json

_MEPZ_NOTIFICATION_FILE = _MEPZ_Path(r"E:\Python project for bot\NewsExportImport\data\website_notifications.json")


def _mepz_load_notifications():
    try:
        if _MEPZ_NOTIFICATION_FILE.exists():
            data = _MEPZ_json.loads(_MEPZ_NOTIFICATION_FILE.read_text(encoding="utf-8", errors="ignore"))
            if isinstance(data, list):
                return data
    except Exception:
        pass

    return []


def show_mepz_notification_box():
    notifications = _mepz_load_notifications()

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

    st.markdown("### ðŸ”” Notification Centre")

    if not notifications:
        st.info("No website notifications yet. After the newsbot runs, updates will appear here automatically.")
        return

    latest = notifications[0]
    quality = latest.get("quality", {})

    st.markdown(
        f"""
        <div class="mepz-notification-box">
            <div class="mepz-notification-success">SUCCESS</div>
            <div class="mepz-notification-title">{latest.get("title", "MEPZ Trade Intelligence Update")}</div>
            <div class="mepz-notification-meta">
                <b>Date and Time:</b> {latest.get("date_time", "Not available")}<br>
                <b>Run Slot:</b> {latest.get("slot", "Not available")}<br>
                <b>Database Records Today:</b> {latest.get("database_records_today", "Not available")}<br>
                <b>Latest PDF:</b> {latest.get("latest_pdf", "Not available")}<br>
                <b>Selected Complete News:</b> {quality.get("selected_count", "Not available")}<br>
                <b>Duplicate/Repetitive Stories Removed:</b> {quality.get("duplicates_removed", "Not available")}<br>
                <b>Incomplete/Title-only Items Skipped:</b> {quality.get("incomplete_skipped", "Not available")}<br><br>
                {latest.get("message", "")}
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
# ---------- END MEPZ WEBSITE NOTIFICATION BOX ----------
'''

def insert_after_set_page_config(source, insert_block):
    marker = "st.set_page_config("
    start = source.find(marker)

    if start == -1:
        imp = "import streamlit as st"
        if imp in source:
            return source.replace(imp, imp + "\n\n" + insert_block, 1)
        return insert_block + "\n\n" + source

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
        return source + "\n\n" + insert_block

    return source[:end] + "\n\n" + insert_block + "\n" + source[end:]

text = insert_after_set_page_config(text, block)

# Show notification box near the top after init_db if possible.
if "show_mepz_notification_box()" not in text:
    if "init_db()" in text:
        text = text.replace("init_db()", "init_db()\nshow_mepz_notification_box()", 1)
    else:
        # fallback: call after block definition
        text = text.replace(
            "# ---------- END MEPZ WEBSITE NOTIFICATION BOX ----------",
            "# ---------- END MEPZ WEBSITE NOTIFICATION BOX ----------\nshow_mepz_notification_box()",
            1,
        )

path.write_text(text, encoding="utf-8")

print("Website notification box added to dashboard.")
print("Backup saved:")
print(backup)
'@ | Set-Content -Path $PatchDashboardPy -Encoding UTF8

& $Python $PatchDashboardPy

# ------------------------------------------------------------
# 3. Compile
# ------------------------------------------------------------
& $Python -m py_compile "$NewsBot\notify_news_ready.py"
& $Python -m py_compile "$Dashboard\dashboard.py"

Write-Host ""
Write-Host "WEBSITE NOTIFICATION BOX PATCH COMPLETED."
Write-Host "Teams webhook error will no longer block notification."
Write-Host "Notifications will show inside the dashboard."


