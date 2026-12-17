from pathlib import Path
from datetime import datetime
import subprocess
import sys
import os

BASE = Path(r"E:\Python project for bot\NewsExportImport")
LOG_DIR = BASE / "logs"
STATE_DIR = BASE / "slot_state"
LOCK_FILE = BASE / "newsbot_running.lock"

LOG_DIR.mkdir(parents=True, exist_ok=True)
STATE_DIR.mkdir(parents=True, exist_ok=True)


def log_line(log_file, message):
    time_text = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"[{time_text}] {message}\n")


def inside_slot_window(slot):
    now = datetime.now()
    hour = now.hour

    if slot == "morning":
        # Morning main slot: 8 AM to 9 AM
        # Catch-up allowed until 12 Noon
        return 8 <= hour < 12

    if slot == "afternoon":
        # Afternoon slot: 3 PM to 4 PM
        return 15 <= hour < 16

    return False


def run_python_script(script_name, log_file, extra_args=None):
    script_path = BASE / script_name

    if not script_path.exists():
        log_line(log_file, f"Skipped missing file: {script_name}")
        return 0

    cmd = [sys.executable, script_name]

    if extra_args:
        cmd.extend(extra_args)

    log_line(log_file, "Running: " + " ".join(cmd))

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    with open(log_file, "a", encoding="utf-8") as f:
        result = subprocess.run(
            cmd,
            cwd=str(BASE),
            stdout=f,
            stderr=subprocess.STDOUT,
            text=True,
            env=env,
        )

    log_line(log_file, f"Finished {script_name} with code {result.returncode}")
    return result.returncode


def run_slot(slot, force=False):
    today = datetime.now().strftime("%Y-%m-%d")
    slot_name = "morning" if slot == "morning" else "afternoon"

    log_file = LOG_DIR / f"newsbot_{slot_name}_{today}.log"
    done_file = STATE_DIR / f"{slot_name}_{today}.done"

    if not force:
        if not inside_slot_window(slot_name):
            log_line(log_file, f"Outside {slot_name} slot window. Skipping.")
            print(f"Outside {slot_name} slot window. Skipping.")
            return

        if done_file.exists():
            log_line(log_file, f"{slot_name} slot already completed today. Skipping.")
            print(f"{slot_name} slot already completed today. Skipping.")
            return

    if LOCK_FILE.exists():
        log_line(log_file, "Another newsbot run is already active. Skipping.")
        print("Another newsbot run is already active. Skipping.")
        return

    LOCK_FILE.write_text(f"{slot_name} started at {datetime.now()}", encoding="utf-8")

    try:
        log_line(log_file, "========================================")
        log_line(log_file, f"MEPZ NewsBot {slot_name} slot started")
        log_line(log_file, "========================================")

        run_python_script("newsbot.py", log_file, ["--once"])
        run_python_script("desk_collector.py", log_file)
        run_python_script("central_sez_month_collector.py", log_file)
        run_python_script("official_central_sez_site_collector.py", log_file)
        run_python_script("clean_duplicate_news.py", log_file)

        pdf_slot = "morning" if slot_name == "morning" else "evening"
        run_python_script("generate_pdf_from_sqlite.py", log_file, ["--slot", pdf_slot])

        run_python_script("notify_news_ready.py", log_file)

        health_check = Path(r"E:\Python project for bot\final_health_check.py")
        if health_check.exists():
            log_line(log_file, "Running final health check")
            with open(log_file, "a", encoding="utf-8") as f:
                subprocess.run(
                    [sys.executable, str(health_check)],
                    cwd=str(BASE),
                    stdout=f,
                    stderr=subprocess.STDOUT,
                    text=True,
                )

        done_file.write_text(
            f"{slot_name} slot completed at {datetime.now()}",
            encoding="utf-8",
        )

        log_line(log_file, f"MEPZ NewsBot {slot_name} slot completed successfully.")
        print(f"MEPZ NewsBot {slot_name} slot completed successfully.")

    finally:
        try:
            LOCK_FILE.unlink()
        except Exception:
            pass


if __name__ == "__main__":
    slot = "afternoon"
    force = False

    for arg in sys.argv[1:]:
        if arg.lower() in ["morning", "afternoon"]:
            slot = arg.lower()

        if arg.lower() == "--force":
            force = True

    run_slot(slot, force=force)



