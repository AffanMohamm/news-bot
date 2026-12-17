from pathlib import Path
import re

path = Path(r"E:\Python project for bot\NewsExportImport\generate_pdf_from_sqlite.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_strong_pdf_duplicate_fix.py")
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


# -------------------------------------------------
# 1. Replace weak title_words + is_duplicate_story
#    with stronger duplicate story detection.
# -------------------------------------------------
strong_duplicate_code = r'''
def normalize_duplicate_text(value):
    value = clean_text(value).lower()

    value = value.replace("u.s.", "us")
    value = value.replace("u.k.", "uk")
    value = value.replace("e.u.", "eu")
    value = value.replace("&", " and ")

    value = re.sub(r"https?://\S+", " ", value)
    value = re.sub(r"[^a-z0-9 ]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()

    return value


def canonical_url_for_duplicate(url):
    url = clean_text(url).lower().strip()

    if not url:
        return ""

    url = url.split("#")[0]
    url = url.split("?")[0]
    url = url.replace("https://", "").replace("http://", "")
    url = url.replace("www.", "")
    url = url.rstrip("/")

    return url


def title_words(title):
    title = normalize_duplicate_text(title)

    stop_words = {
        "the", "a", "an", "of", "to", "in", "on", "for", "and", "or",
        "with", "from", "by", "at", "as", "is", "are", "was", "were",
        "will", "may", "could", "should", "news", "update", "updates",
        "latest", "report", "reports", "says", "said", "india", "indian",
        "business", "trade", "economic", "economy", "export", "exports",
        "import", "imports", "global", "market", "markets", "company",
        "companies", "govt", "government", "minister", "union", "new"
    }

    words = []

    for word in title.split():
        if len(word) < 3:
            continue

        if word in stop_words:
            continue

        words.append(word)

    return set(words)


def summary_words_for_duplicate(summary):
    summary = normalize_duplicate_text(summary)

    stop_words = {
        "the", "a", "an", "of", "to", "in", "on", "for", "and", "or",
        "with", "from", "by", "at", "as", "is", "are", "was", "were",
        "will", "may", "could", "should", "this", "that", "these", "those",
        "india", "indian", "trade", "business", "businesses", "companies",
        "company", "export", "exports", "market", "markets", "global",
        "development", "update", "sez", "units", "mepez", "mepz",
        "economic", "economy", "international", "growth", "support",
        "opportunities", "foreign", "domestic"
    }

    words = []

    for word in summary.split():
        if len(word) < 4:
            continue

        if word in stop_words:
            continue

        words.append(word)

    return set(words)


def exact_story_key(row):
    title = strip_source_from_title(row["title"], row["source"])
    words = list(title_words(title))

    if not words:
        return ""

    words = sorted(words)

    return " ".join(words[:14])


def make_seen_story(row):
    title = strip_source_from_title(row["title"], row["source"])
    summary = clean_text(row["summary"])
    url = canonical_url_for_duplicate(row["url"])

    return {
        "url": url,
        "exact_key": exact_story_key(row),
        "title_words": title_words(title),
        "summary_words": summary_words_for_duplicate(summary),
    }


def is_duplicate_story(row, seen_stories):
    current = make_seen_story(row)

    if current["url"]:
        for old in seen_stories:
            if old.get("url") and old.get("url") == current["url"]:
                return True

    if current["exact_key"]:
        for old in seen_stories:
            if old.get("exact_key") and old.get("exact_key") == current["exact_key"]:
                return True

    current_title_words = current["title_words"]
    current_summary_words = current["summary_words"]

    for old in seen_stories:
        old_title_words = old.get("title_words", set())
        old_summary_words = old.get("summary_words", set())

        if current_title_words and old_title_words:
            title_overlap = len(current_title_words.intersection(old_title_words))
            title_smaller = min(len(current_title_words), len(old_title_words))

            if title_smaller > 0:
                title_ratio = title_overlap / title_smaller

                # Same story with slightly different headline.
                if title_overlap >= 5 and title_ratio >= 0.62:
                    return True

                # Short headline duplicate.
                if title_smaller <= 6 and title_overlap >= 4 and title_ratio >= 0.70:
                    return True

        if current_summary_words and old_summary_words:
            summary_overlap = len(current_summary_words.intersection(old_summary_words))
            summary_smaller = min(len(current_summary_words), len(old_summary_words))

            if summary_smaller > 0:
                summary_ratio = summary_overlap / summary_smaller

                # Same story even if title wording is different.
                if summary_overlap >= 8 and summary_ratio >= 0.55:
                    return True

    return False
'''

text = replace_function(text, "title_words", strong_duplicate_code)

# Remove old is_duplicate_story if it still remains separately.
# The replacement above already includes a new is_duplicate_story.
second_is_dup = text.find("\ndef is_duplicate_story(", text.find("def is_duplicate_story(") + 1)

if second_is_dup != -1:
    next_def = text.find("\ndef ", second_is_dup + 1)
    if next_def == -1:
        next_def = len(text)
    text = text[:second_is_dup] + "\n" + text[next_def:]


# -------------------------------------------------
# 2. Replace filter_main_gemini_rows so duplicate
#    removal happens before final 32 selection.
# -------------------------------------------------
text = replace_function(
    text,
    "filter_main_gemini_rows",
    r'''
def filter_main_gemini_rows(rows):
    allowed_categories = set(ORIGINAL_7_CATEGORIES.keys())

    good_rows = []

    for row in rows:
        category = clean_text(row["category"])
        title = clean_text(row["title"])

        if category not in allowed_categories:
            continue

        summary = clean_text(row["summary"])
        trade = clean_text(row["trade_impact"])
        sez = clean_text(row["sez_relevance"])
        tap = clean_text(row["tap_relevance"])

        if not is_real_gemini_text(summary, title):
            continue

        if not is_real_gemini_text(trade, title):
            continue

        if not is_real_gemini_text(sez, title):
            continue

        if not is_real_gemini_text(tap, title):
            continue

        good_rows.append(row)

    unique_rows = []
    seen_stories = []

    for row in good_rows:
        if len(unique_rows) >= MAX_NEWS:
            break

        if is_duplicate_story(row, seen_stories):
            continue

        seen_stories.append(make_seen_story(row))
        unique_rows.append(row)

    return unique_rows
'''
)

path.write_text(text, encoding="utf-8")

print("Strong duplicate removal added to PDF generator.")
print("PDF will keep maximum 32 unique Gemini summarized news only.")
print("Backup saved here:")
print(backup)



