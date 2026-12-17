from pathlib import Path

path = Path(r"E:\Python project for bot\NewsExportImport\generate_pdf_from_sqlite.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_missing_strip_source_fix.py")
backup.write_text(text, encoding="utf-8")

helper = r'''

def strip_source_from_title(title, source=""):
    title = clean_text(title)
    source = clean_text(source)

    if source:
        title = re.sub(rf"\s+-\s+{re.escape(source)}\s*$", "", title, flags=re.IGNORECASE)
        title = re.sub(rf"\s+{re.escape(source)}\s*$", "", title, flags=re.IGNORECASE)

    # Remove common news source suffix like " - Business Standard"
    title = re.sub(r"\s+-\s+[A-Za-z0-9 .&|/-]{2,80}$", "", title)
    title = re.sub(r"\s+", " ", title).strip()

    return title

'''

if "def strip_source_from_title(" not in text:
    pos = text.find("def duplicate_clean_title_for_pdf(")

    if pos == -1:
        pos = text.find("def group_rows(")

    if pos == -1:
        raise SystemExit("Could not find place to insert missing helper function.")

    text = text[:pos] + helper + "\n" + text[pos:]

path.write_text(text, encoding="utf-8")

print("Missing strip_source_from_title function added.")
print("Backup saved here:")
print(backup)



