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



