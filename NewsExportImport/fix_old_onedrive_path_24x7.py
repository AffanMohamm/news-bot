from pathlib import Path

roots = [
    Path(r"E:\Python project for bot\NewsExportImport"),
    Path(r"E:\Python project for bot\MEPZDashboard"),
]

old_paths = [
    r"E:\Python project for bot\NewsExportImport\NewsBotOutput",
    r"E:\Python project for bot\NewsExportImport\NewsBotOutput",
]

new_path = r"E:\Python project for bot\NewsExportImport\NewsBotOutput"

allowed_extensions = {
    ".py", ".bat", ".cmd", ".ps1", ".vbs", ".txt", ".env"
}

changed_files = []

for root in roots:
    if not root.exists():
        continue

    for file_path in root.rglob("*"):
        if not file_path.is_file():
            continue

        if file_path.suffix.lower() not in allowed_extensions:
            continue

        # Skip logs
        if "logs" in [p.lower() for p in file_path.parts]:
            continue

        try:
            text = file_path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue

        original = text

        for old in old_paths:
            text = text.replace(old, new_path)

        if text != original:
            backup = file_path.with_suffix(file_path.suffix + ".before_24x7_path_fix")
            backup.write_text(original, encoding="utf-8")
            file_path.write_text(text, encoding="utf-8")
            changed_files.append(str(file_path))

Path(new_path).mkdir(parents=True, exist_ok=True)

print("Old OneDrive path replacement completed.")
print("New output path:")
print(new_path)
print("")
print("Files changed:")
if changed_files:
    for item in changed_files:
        print("-", item)
else:
    print("No files changed. Old path may be built differently in code.")


