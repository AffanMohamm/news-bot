from pathlib import Path
from datetime import datetime
import subprocess
import sys
import time

BASE = Path(r"E:\Python project for bot\NewsExportImport")
LOG_DIR = BASE / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

WATCHER_LOG = LOG_DIR / "slot_watcher.log"


def log(message):
    time_text = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(WATCHER_LOG, "a", encoding="utf-8") as f:
        f.write(f"[{time_text}] {message}\n")


def run_slot(slot):
    script = BASE / "run_news_slot_once.py"

    log(f"Checking {slot} slot")

    subprocess.run(
        [sys.executable, str(script), slot],
        cwd=str(BASE),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        text=True,
    )


def main():
    log("MEPZ NewsBot slot watcher started.")

    while True:
        now = datetime.now()
        hour = now.hour

        try:
            if 8 <= hour < 12:
                run_slot("morning")

            elif 15 <= hour < 16:
                run_slot("afternoon")

        except Exception as e:
            log("Watcher error: " + str(e))

        time.sleep(300)  # check every 5 minutes


if __name__ == "__main__":
    main()



