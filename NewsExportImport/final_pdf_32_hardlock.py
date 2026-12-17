from pathlib import Path
import re

path = Path(r"E:\Python project for bot\NewsExportImport\generate_pdf_from_sqlite.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_final_32_hardlock.py")
backup.write_text(text, encoding="utf-8")


# -------------------------------------------------
# 1. Force MAX_NEWS = 32 everywhere
# -------------------------------------------------
text = re.sub(r"MAX_NEWS\s*=\s*\d+", "MAX_NEWS = 32", text)


# -------------------------------------------------
# 2. Insert final hard lock helper before main()
# -------------------------------------------------
helper = r'''

# -------------------------------------------------
# FINAL HARD LOCK:
# PDF must contain only main newsbot Gemini summarised 32 news.
# -------------------------------------------------

MAIN_NEWSBOT_CATEGORIES_FINAL = {
    "📊 TRADE UPDATES",
    "🚚 LOGISTICS & INDUSTRIAL",
    "🏭 MANUFACTURING & INDUSTRY",
    "📜 POLICY & COMPLIANCE",
    "💰 ECONOMY & FINANCE",
    "📊 SEZ UPDATES",
    "🌐 GLOBAL & EMERGING TRADE",
}


def final_clean_for_check(value):
    try:
        return clean_text(value)
    except Exception:
        if value is None:
            return ""
        return str(value).strip()


def final_is_real_gemini_text(value, title=""):
    value = final_clean_for_check(value)
    title = final_clean_for_check(title)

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
        "suggested review",
        "monitor the item",
    ]

    for phrase in bad_phrases:
        if phrase in low:
            return False

    if title:
        title_low = title.lower().strip()
        value_low = value.lower().strip()

        if value_low == title_low:
            return False

        if title_low in value_low and len(value.split()) <= len(title.split()) + 8:
            return False

    # Real Gemini text must be a proper sentence/paragraph.
    if len(value.split()) < 12:
        return False

    return True


def final_parse_date(row):
    value = final_clean_for_check(row["published_date"])

    if not value:
        return "1900-01-01 00:00:00"

    return value


def final_story_words(title):
    title = final_clean_for_check(title).lower()
    title = re.sub(r"[^a-z0-9 ]+", " ", title)
    title = re.sub(r"\s+", " ", title).strip()

    stop_words = {
        "the", "a", "an", "of", "to", "in", "on", "for", "and", "or",
        "with", "from", "by", "at", "as", "is", "are", "was", "were",
        "will", "may", "could", "should", "news", "update", "updates",
        "latest", "report", "reports", "says", "said", "india", "indian"
    }

    words = []

    for word in title.split():
        if len(word) < 3:
            continue
        if word in stop_words:
            continue
        words.append(word)

    return set(words)


def final_is_duplicate_story(row, seen_sets):
    title = final_clean_for_check(row["title"])
    current = final_story_words(title)

    if not current:
        return False

    for old in seen_sets:
        if not old:
            continue

        overlap = len(current.intersection(old))
        smaller = min(len(current), len(old))

        if smaller <= 0:
            continue

        ratio = overlap / smaller

        if overlap >= 5 and ratio >= 0.70:
            return True

        if smaller <= 6 and overlap >= 4 and ratio >= 0.80:
            return True

    return False


def final_keep_only_main_newsbot_32(rows):
    cleaned_rows = []

    for row in rows:
        category = final_clean_for_check(row["category"])
        title = final_clean_for_check(row["title"])

        if category not in MAIN_NEWSBOT_CATEGORIES_FINAL:
            continue

        summary = final_clean_for_check(row["summary"])
        trade_note = final_clean_for_check(row["trade_impact"])
        sez_note = final_clean_for_check(row["sez_relevance"])
        tap_note = final_clean_for_check(row["tap_relevance"])

        # Main newsbot Gemini rows must have all four proper Gemini fields.
        if not final_is_real_gemini_text(summary, title):
            continue

        if not final_is_real_gemini_text(trade_note, title):
            continue

        if not final_is_real_gemini_text(sez_note, title):
            continue

        if not final_is_real_gemini_text(tap_note, title):
            continue

        cleaned_rows.append(row)

    # Latest first.
    cleaned_rows.sort(key=final_parse_date, reverse=True)

    unique_rows = []
    seen_urls = set()
    seen_sets = []

    for row in cleaned_rows:
        if len(unique_rows) >= 32:
            break

        url = final_clean_for_check(row["url"]).lower()

        if url and url in seen_urls:
            continue

        if final_is_duplicate_story(row, seen_sets):
            continue

        if url:
            seen_urls.add(url)

        seen_sets.append(final_story_words(row["title"]))
        unique_rows.append(row)

    return unique_rows

'''

if "def final_keep_only_main_newsbot_32(rows):" not in text:
    pos = text.find("def main():")

    if pos == -1:
        raise SystemExit("Could not find main() function.")

    text = text[:pos] + helper + "\n\n" + text[pos:]


# -------------------------------------------------
# 3. Force main() to apply hard lock before make_pdf()
# -------------------------------------------------
if "rows = final_keep_only_main_newsbot_32(rows)" not in text:
    text = text.replace(
        "    pdf_path = make_pdf(rows, target_date)",
        "    rows = final_keep_only_main_newsbot_32(rows)\n\n    if not rows:\n        print('No main newsbot Gemini summarized records found for PDF.')\n        return\n\n    pdf_path = make_pdf(rows, target_date)",
        1,
    )


# -------------------------------------------------
# 4. Force PDF count after grouping also to max 32
# -------------------------------------------------
text = text.replace(
    "Total news items: {total_news}.",
    "Total news items: {min(total_news, 32)}.",
)

text = text.replace(
    "Total news items: {total_news}",
    "Total news items: {min(total_news, 32)}",
)


# -------------------------------------------------
# 5. Make sure group_rows cannot add more than 32
# -------------------------------------------------
if "if total_added >= 32:" not in text:
    text = text.replace(
        "if total_added >= MAX_NEWS:",
        "if total_added >= 32:",
    )

    text = text.replace(
        "if total_added >= 90:",
        "if total_added >= 32:",
    )


# -------------------------------------------------
# 6. Force category order only original 7
# -------------------------------------------------
new_category_block = '''CATEGORY_ORDER = [
    "TRADE UPDATES",
    "LOGISTICS & INDUSTRIAL",
    "MANUFACTURING & INDUSTRY",
    "POLICY & COMPLIANCE",
    "ECONOMY & FINANCE",
    "SEZ UPDATES",
    "GLOBAL & EMERGING TRADE",
]'''

text = re.sub(
    r"CATEGORY_ORDER\s*=\s*\[[\s\S]*?\]",
    new_category_block,
    text,
    count=1,
)


path.write_text(text, encoding="utf-8")

print("FINAL HARD LOCK APPLIED.")
print("PDF will now contain only latest 32 unique main newsbot Gemini summarized records.")
print("Backup saved here:")
print(backup)



