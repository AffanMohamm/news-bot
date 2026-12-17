from pathlib import Path
import re

path = Path(r"E:\Python project for bot\NewsExportImport\generate_local_pdf_from_db.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_text_wrap.py")
backup.write_text(text, encoding="utf-8")

style_variables = [
    "title_style",
    "center_style",
    "note_style",
    "category_style",
    "news_title_style",
    "meta_style",
    "hashtags_style",
    "subhead_style",
    "body_style",
    "link_style",
]

for var in style_variables:
    pattern = rf"({var}\s*=\s*ParagraphStyle\([\s\S]*?\n\s*\))"

    match = re.search(pattern, text)
    if not match:
        continue

    block = match.group(1)

    if "wordWrap" in block:
        continue

    new_block = block.rsplit("\n", 1)[0] + ',\n        wordWrap="CJK",\n        splitLongWords=1,\n    )'

    text = text.replace(block, new_block, 1)

path.write_text(text, encoding="utf-8")

print("PDF text wrap added.")
print("Backup saved here:")
print(backup)



