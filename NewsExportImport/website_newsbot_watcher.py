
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



