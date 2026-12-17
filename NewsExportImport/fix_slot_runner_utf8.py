from pathlib import Path

path = Path(r"E:\Python project for bot\NewsExportImport\run_news_slot_once.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_utf8_fix.py")
backup.write_text(text, encoding="utf-8")

old = '''    with open(log_file, "a", encoding="utf-8") as f:
        result = subprocess.run(
            cmd,
            cwd=str(BASE),
            stdout=f,
            stderr=subprocess.STDOUT,
            text=True,
        )
'''

new = '''    env = os.environ.copy()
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
'''

if old not in text:
    raise SystemExit("Could not find subprocess block in run_news_slot_once.py")

text = text.replace(old, new, 1)

path.write_text(text, encoding="utf-8")

print("UTF-8 fix applied to run_news_slot_once.py")
print("Backup saved here:")
print(backup)



