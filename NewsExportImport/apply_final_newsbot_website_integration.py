from pathlib import Path
import re

NEWSBOT_DIR = Path(r"E:\Python project for bot\NewsExportImport")
DASHBOARD_DIR = Path(r"E:\Python project for bot\MEPZDashboard")
PYTHON_EXE = r"E:\Python\Python314\python.exe"

DASHBOARD_FILE = DASHBOARD_DIR / "dashboard.py"
NOTIFY_FILE = NEWSBOT_DIR / "notify_news_ready.py"
WATCHER_FILE = NEWSBOT_DIR / "website_newsbot_watcher.py"
PDF_FILE = NEWSBOT_DIR / "generate_local_pdf_from_db.py"

LOG_DIR = NEWSBOT_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)


# -------------------------------------------------
# 1. Professional Teams notification
# -------------------------------------------------
notify_code = r'''
from pathlib import Path
from datetime import datetime
import sqlite3
import requests

BASE = Path(r"E:\Python project for bot\NewsExportImport")
DB_PATH = BASE / "data" / "trade_news.db"
PDF_DIR = BASE / "NewsBotOutput"
LOG_PATH = BASE / "pdf_duplicate_removed_log.txt"

WEBHOOK_FILE = BASE / "teams_webhook.txt"
DASHBOARD_LINK_FILE = BASE / "dashboard_link.txt"


def read_text_file(path, default=""):
    try:
        if path.exists():
            return path.read_text(encoding="utf-8", errors="ignore").strip()
    except Exception:
        pass
    return default


def latest_pdf():
    try:
        if not PDF_DIR.exists():
            return None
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
        date_columns = [
            c for c in columns
            if c.lower() in [
                "date", "published", "published_at", "published_date",
                "created_at", "saved_at", "timestamp", "run_date"
            ]
        ]

        if date_columns:
            where = " OR ".join([f"{c} LIKE ?" for c in date_columns])
            params = [f"%{today}%" for _ in date_columns]
            row = conn.execute(f"SELECT COUNT(*) AS c FROM articles WHERE {where}", params).fetchone()
            conn.close()
            return row["c"]

        row = conn.execute("SELECT COUNT(*) AS c FROM articles").fetchone()
        conn.close()
        return row["c"]

    except Exception:
        return "Not available"


def duplicate_summary():
    if not LOG_PATH.exists():
        return "Duplicate removal log not available."

    try:
        text = LOG_PATH.read_text(encoding="utf-8", errors="ignore")
        selected = ""
        removed_count = 0
        incomplete_count = 0

        for line in text.splitlines():
            if line.startswith("Selected complete unique news count"):
                selected = line.strip()

            if "| Reason:" in line and "missing" not in line.lower():
                removed_count += 1

            if "| Reason:" in line and "missing" in line.lower():
                incomplete_count += 1

        parts = []
        if selected:
            parts.append(selected)
        parts.append(f"Duplicate or repetitive stories removed: {removed_count}")
        parts.append(f"Incomplete/title-only items skipped: {incomplete_count}")

        return "\n".join(parts)

    except Exception:
        return "Duplicate removal summary not available."


def current_slot():
    hour = datetime.now().hour
    if 8 <= hour < 12:
        return "Morning Slot"
    if 15 <= hour < 16:
        return "Afternoon Slot"
    return "Manual / Off-slot Run"


def send_notification():
    webhook = read_text_file(WEBHOOK_FILE)
    if not webhook:
        print("Teams webhook missing.")
        return

    dashboard_link = read_text_file(DASHBOARD_LINK_FILE, "http://localhost:8501")
    pdf = latest_pdf()

    pdf_name = pdf.name if pdf else "PDF not available"
    pdf_folder = str(PDF_DIR)

    now_text = datetime.now().strftime("%d %B %Y, %I:%M %p")
    article_count = count_today_articles()
    dup_text = duplicate_summary()

    message = f"""MEPZ Trade Intelligence Update

The scheduled MEPZ Trade Intelligence update has been generated successfully.

Date and Time: {now_text}
Run Slot: {current_slot()}
Today's Database Records: {article_count}
Latest PDF Report: {pdf_name}

Quality Control:
{dup_text}

Dashboard Link:
{dashboard_link}

PDF Location:
{pdf_folder}

This is an automated official update from the MEPZ Trade Intelligence News Bot."""

    payload = {"text": message}

    try:
        response = requests.post(webhook, json=payload, timeout=30)
        print("Teams response status:", response.status_code)

        if response.status_code >= 300:
            print("Teams response text:", response.text[:1000])
        else:
            print("Formal Teams notification sent successfully.")

    except Exception as e:
        print("Teams notification failed:", e)


if __name__ == "__main__":
    send_notification()
'''

NOTIFY_FILE.write_text(notify_code, encoding="utf-8")
print("Updated formal Teams notification:", NOTIFY_FILE)


# -------------------------------------------------
# 2. Website background newsbot watcher
# -------------------------------------------------
watcher_code = r'''
from pathlib import Path
from datetime import datetime
import subprocess
import sys
import os
import time

BASE = Path(r"E:\Python project for bot\NewsExportImport")
PYTHON = r"E:\Python\Python314\python.exe"

LOG_DIR = BASE / "logs"
STATE_DIR = BASE / "slot_state"
LOCK_FILE = BASE / "newsbot_running.lock"
PID_FILE = LOG_DIR / "website_newsbot_watcher.pid"

LOG_DIR.mkdir(parents=True, exist_ok=True)
STATE_DIR.mkdir(parents=True, exist_ok=True)

WATCHER_LOG = LOG_DIR / "website_newsbot_watcher.log"


def log(message):
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}"
    with open(WATCHER_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def inside_slot(slot):
    hour = datetime.now().hour

    if slot == "morning":
        # Main slot 8 AM to 9 AM.
        # Catch-up window allowed until 12 Noon.
        return 8 <= hour < 12

    if slot == "afternoon":
        # Afternoon slot 3 PM to 4 PM.
        return 15 <= hour < 16

    return False


def already_done(slot):
    today = datetime.now().strftime("%Y-%m-%d")
    done_file = STATE_DIR / f"{slot}_{today}.done"
    return done_file.exists()


def mark_done(slot):
    today = datetime.now().strftime("%Y-%m-%d")
    done_file = STATE_DIR / f"{slot}_{today}.done"
    done_file.write_text(f"{slot} completed at {datetime.now()}", encoding="utf-8")


def remove_old_lock_if_needed():
    if not LOCK_FILE.exists():
        return

    age = datetime.now() - datetime.fromtimestamp(LOCK_FILE.stat().st_mtime)

    if age.total_seconds() > 3 * 60 * 60:
        log("Old lock file found. Removing stale lock.")
        try:
            LOCK_FILE.unlink()
        except Exception:
            pass


def run_step(name, args, log_file):
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    script_path = BASE / args[0]
    if not script_path.exists():
        log(f"Skipped missing file: {args[0]}")
        return 0

    cmd = [PYTHON] + args

    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"\nRunning: {name}\n")
        result = subprocess.run(
            cmd,
            cwd=str(BASE),
            stdout=f,
            stderr=subprocess.STDOUT,
            text=True,
            env=env,
        )
        f.write(f"\nFinished: {name} | Exit code: {result.returncode}\n")

    return result.returncode


def run_slot(slot):
    if not inside_slot(slot):
        return

    if already_done(slot):
        return

    remove_old_lock_if_needed()

    if LOCK_FILE.exists():
        log(f"{slot}: another newsbot run appears active. Skipping.")
        return

    today = datetime.now().strftime("%Y-%m-%d")
    log_file = LOG_DIR / f"{slot}_website_auto_{today}.log"

    LOCK_FILE.write_text(f"{slot} started at {datetime.now()}", encoding="utf-8")

    try:
        log(f"{slot} slot started from website background watcher.")

        with open(log_file, "a", encoding="utf-8") as f:
            f.write("========================================\n")
            f.write(f"MEPZ NewsBot {slot} website auto run started at {datetime.now()}\n")
            f.write("========================================\n")

        run_step("newsbot.py", ["newsbot.py", "--once"], log_file)
        run_step("desk_collector.py", ["desk_collector.py"], log_file)
        run_step("central_sez_month_collector.py", ["central_sez_month_collector.py"], log_file)
        run_step("official_central_sez_site_collector.py", ["official_central_sez_site_collector.py"], log_file)
        run_step("clean_duplicate_news.py", ["clean_duplicate_news.py"], log_file)

        pdf_slot = "morning" if slot == "morning" else "evening"
        run_step("generate_local_pdf_from_db.py", ["generate_local_pdf_from_db.py", "--slot", pdf_slot], log_file)

        run_step("notify_news_ready.py", ["notify_news_ready.py"], log_file)

        mark_done(slot)
        log(f"{slot} slot completed successfully.")

    except Exception as e:
        log(f"{slot} slot failed: {e}")

    finally:
        try:
            LOCK_FILE.unlink()
        except Exception:
            pass


def main():
    PID_FILE.write_text(str(os.getpid()), encoding="utf-8")
    log("Website newsbot watcher started.")
    log("Morning window: 8 AM to 12 Noon. Afternoon window: 3 PM to 4 PM.")

    while True:
        try:
            run_slot("morning")
            run_slot("afternoon")
        except Exception as e:
            log("Watcher loop error: " + str(e))

        time.sleep(300)


if __name__ == "__main__":
    main()
'''

WATCHER_FILE.write_text(watcher_code, encoding="utf-8")
print("Created website background watcher:", WATCHER_FILE)


# -------------------------------------------------
# 3. Patch dashboard.py to start watcher automatically
# -------------------------------------------------
dashboard = DASHBOARD_FILE.read_text(encoding="utf-8", errors="ignore")
dashboard_backup = DASHBOARD_FILE.with_suffix(".before_website_newsbot_integration.py")
dashboard_backup.write_text(dashboard, encoding="utf-8")

watcher_start_code = r'''
# ---------- MEPZ website-newsbot background integration ----------
def _mepz_pid_is_running(pid):
    import subprocess

    try:
        result = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}"],
            capture_output=True,
            text=True,
        )
        return str(pid) in result.stdout
    except Exception:
        return False


def start_mepz_newsbot_background_watcher():
    import subprocess
    from pathlib import Path

    watcher = Path(r"E:\Python project for bot\NewsExportImport\website_newsbot_watcher.py")
    log_dir = Path(r"E:\Python project for bot\NewsExportImport\logs")
    pid_file = log_dir / "website_newsbot_watcher.pid"

    log_dir.mkdir(parents=True, exist_ok=True)

    if not watcher.exists():
        return

    if pid_file.exists():
        try:
            old_pid = int(pid_file.read_text(encoding="utf-8", errors="ignore").strip())
            if _mepz_pid_is_running(old_pid):
                return
        except Exception:
            pass

    creationflags = 0
    try:
        creationflags = subprocess.CREATE_NO_WINDOW
    except Exception:
        creationflags = 0

    subprocess.Popen(
        [r"E:\Python\Python314\python.exe", str(watcher)],
        cwd=r"E:\Python project for bot\NewsExportImport",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags,
    )
# ---------- End MEPZ website-newsbot background integration ----------
'''

if "MEPZ website-newsbot background integration" not in dashboard:
    marker = "import streamlit as st"
    if marker not in dashboard:
        raise SystemExit("Could not find import streamlit as st in dashboard.py")

    dashboard = dashboard.replace(marker, marker + "\n\n" + watcher_start_code, 1)

if "start_mepz_newsbot_background_watcher()" not in dashboard:
    if "init_db()" in dashboard:
        dashboard = dashboard.replace("init_db()", "init_db()\nstart_mepz_newsbot_background_watcher()", 1)
    else:
        marker = "# -------------------------------------------------"
        dashboard = dashboard.replace(marker, "start_mepz_newsbot_background_watcher()\n\n" + marker, 1)

DASHBOARD_FILE.write_text(dashboard, encoding="utf-8")
print("Patched dashboard to start background watcher.")
print("Dashboard backup:", dashboard_backup)


# -------------------------------------------------
# 4. PDF summary should be 2-3 lines, not one short line
# -------------------------------------------------
if PDF_FILE.exists():
    pdf_text = PDF_FILE.read_text(encoding="utf-8", errors="ignore")
    pdf_backup = PDF_FILE.with_suffix(".before_summary_2_3_lines.py")
    pdf_backup.write_text(pdf_text, encoding="utf-8")

    # Make summary longer in PDF, while keeping impact sections crisp.
    pdf_text = pdf_text.replace(
        "Paragraph(short_text(summary, 260), body_style)",
        "Paragraph(short_text(summary, 520), body_style)"
    )

    pdf_text = pdf_text.replace(
        "block.append(p(short_text(summary, 260), body_style))",
        "block.append(p(short_text(summary, 520), body_style))"
    )

    PDF_FILE.write_text(pdf_text, encoding="utf-8")
    print("PDF summary length updated to 2-3 lines.")
    print("PDF backup:", pdf_backup)


# -------------------------------------------------
# 5. Patch Gemini summary prompt if standard prompt block exists
# -------------------------------------------------
newsbot_file = NEWSBOT_DIR / "newsbot.py"
if newsbot_file.exists():
    nb = newsbot_file.read_text(encoding="utf-8", errors="ignore")
    nb_backup = newsbot_file.with_suffix(".before_summary_prompt_update.py")
    nb_backup.write_text(nb, encoding="utf-8")

    prompt_note = (
        "IMPORTANT SUMMARY STYLE: Write the main news summary in 2 to 3 crisp sentences, "
        "around 45 to 75 words. Do not write a single-line summary. "
        "Use formal official language. Focus on what happened, why it matters, and the trade/SEZ relevance.\\n\\n"
    )

    start = nb.find("def call_gemini_for_summary")
    if start != -1:
        end = nb.find("\ndef ", start + 1)
        if end == -1:
            end = len(nb)

        function_block = nb[start:end]

        if "IMPORTANT SUMMARY STYLE" not in function_block:
            replaced = False

            for marker in ['prompt = f"""', "prompt = f'''", 'prompt = """', "prompt = '''"]:
                pos = function_block.find(marker)
                if pos != -1:
                    insert_pos = pos + len(marker)
                    function_block = function_block[:insert_pos] + "\n" + prompt_note + function_block[insert_pos:]
                    replaced = True
                    break

            if replaced:
                nb = nb[:start] + function_block + nb[end:]
                newsbot_file.write_text(nb, encoding="utf-8")
                print("Gemini summary prompt updated for 2-3 sentence summaries.")
            else:
                print("Could not find prompt assignment inside call_gemini_for_summary. No prompt change made.")
        else:
            print("Gemini summary prompt already has 2-3 sentence instruction.")
    else:
        print("call_gemini_for_summary not found. No Gemini prompt change made.")

print("\nFinal integration patch completed.")


