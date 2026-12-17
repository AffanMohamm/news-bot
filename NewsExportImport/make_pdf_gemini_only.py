from pathlib import Path
import re

path = Path(r"E:\Python project for bot\NewsExportImport\generate_pdf_from_sqlite.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_gemini_only_pdf.py")
backup.write_text(text, encoding="utf-8")


def replace_function(source, function_name, new_code):
    start = source.find(f"def {function_name}(")

    if start == -1:
        print(f"Function not found: {function_name}")
        return source

    next_def = source.find("\ndef ", start + 1)

    if next_def == -1:
        next_def = len(source)

    return source[:start] + new_code.strip() + "\n\n" + source[next_def:]


helper_code = r'''

def valid_gemini_text(value):
    value = clean_text(value)

    if not value:
        return False

    try:
        if is_hash_like(value):
            return False
    except Exception:
        pass

    low = value.lower()

    bad_phrases = [
        "not available",
        "summary not available",
        "quick review note",
        "review for india-level",
        "review for tariff change",
        "review for tamil nadu",
        "review the source",
        "this is an india-level",
        "this item may be reviewed",
        "this news may be reviewed",
        "may be reviewed for",
        "this update has been identified as relevant",
        "monitor the item",
        "suggested review",
    ]

    for phrase in bad_phrases:
        if phrase in low:
            return False

    # Real Gemini summaries/notes should be proper paragraphs, not just title fragments.
    if len(value.split()) < 14:
        return False

    return True


def is_gemini_ready_row(row):
    title = clean_text(row["title"])
    source = clean_text(row["source"])

    summary = clean_text(row["summary"])
    trade_note = clean_text(row["trade_impact"])
    sez_note = clean_text(row["sez_relevance"])
    tap_note = clean_text(row["tap_relevance"])

    # Remove source/title-only records.
    title_like = title.lower().strip()

    if summary.lower().strip() == title_like:
        return False

    if source and summary.lower().strip() == f"{title} {source}".lower().strip():
        return False

    # PDF must contain all four real Gemini fields.
    return (
        valid_gemini_text(summary)
        and valid_gemini_text(trade_note)
        and valid_gemini_text(sez_note)
        and valid_gemini_text(tap_note)
    )

'''

if "def valid_gemini_text(value):" not in text:
    insert_pos = text.find("def should_include_in_pdf(")

    if insert_pos == -1:
        insert_pos = text.find("def get_rows(")

    if insert_pos == -1:
        raise SystemExit("Could not find place to insert Gemini helper.")

    text = text[:insert_pos] + helper_code + "\n\n" + text[insert_pos:]


# Make should_include_in_pdf require Gemini-ready content.
old_line = "return bool(pdf_group_name(category))"
new_line = "return bool(pdf_group_name(category)) and is_gemini_ready_row(row)"

if old_line in text:
    text = text.replace(old_line, new_line, 1)
else:
    print("Could not find return bool(pdf_group_name(category)) line.")


# Replace PDF content functions so they use only stored Gemini fields.
text = replace_function(
    text,
    "make_summary",
    r'''
def make_summary(row):
    return clean_text(row["summary"])
'''
)

text = replace_function(
    text,
    "make_trade_note",
    r'''
def make_trade_note(row):
    return clean_text(row["trade_impact"])
'''
)

text = replace_function(
    text,
    "make_sez_note",
    r'''
def make_sez_note(row):
    return clean_text(row["sez_relevance"])
'''
)

text = replace_function(
    text,
    "make_tap_note",
    r'''
def make_tap_note(row):
    return clean_text(row["tap_relevance"])
'''
)

text = replace_function(
    text,
    "make_hashtags",
    r'''
def make_hashtags(row):
    return clean_text(row["hashtags"])
'''
)

# Remove Quick Review wording if any old template still has it.
text = text.replace("Quick Review Note", "Trade Note")

# Make heading message clear.
text = text.replace(
    "End-of-day compilation of trade intelligence updates.",
    "End-of-day compilation of Gemini-summarised trade intelligence updates only."
)

text = text.replace(
    "End-of-day compilation of news already shared through the Trade Intelligence Bot.",
    "End-of-day compilation of Gemini-summarised trade intelligence updates only."
)

path.write_text(text, encoding="utf-8")

print("PDF generator patched.")
print("Now PDF will include only Gemini-summarised news.")
print("Rows without real Summary + Trade Note + SEZ Note + TAP Note will be skipped.")
print("Backup saved here:")
print(backup)



