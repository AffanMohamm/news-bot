from pathlib import Path
import re

path = Path(r"E:\Python project for bot\NewsExportImport\generate_pdf_from_sqlite.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_pdf_duplicate_story_fix.py")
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
# 1. Let get_rows bring more candidates.
# Final PDF limit will be applied after duplicate removal.
# -------------------------------------------------
text = text.replace(
    "return filtered[:MAX_NEWS]",
    "return filtered"
)


# -------------------------------------------------
# 2. Add strong duplicate-story helpers before group_rows
# -------------------------------------------------
duplicate_helper = r'''

def duplicate_clean_title_for_pdf(title):
    title = clean_text(title)
    title = title.lower()

    title = title.replace("u.s.", "us")
    title = title.replace("u.k.", "uk")
    title = title.replace("e.u.", "eu")

    title = re.sub(r"https?://\S+", " ", title)
    title = re.sub(r"[^a-z0-9 ]+", " ", title)
    title = re.sub(r"\s+", " ", title).strip()

    return title


def duplicate_story_words(title):
    title = duplicate_clean_title_for_pdf(title)

    stop_words = {
        "the", "a", "an", "of", "to", "in", "on", "for", "and", "or",
        "with", "from", "by", "at", "as", "is", "are", "was", "were",
        "be", "been", "being", "will", "may", "can", "could", "should",
        "news", "update", "updates", "latest", "report", "reports",
        "says", "said", "over", "amid", "after", "before", "into",
        "its", "his", "her", "their", "this", "that", "these", "those",
        "india", "indian"
    }

    words = []

    for word in title.split():
        if len(word) < 3:
            continue

        if word in stop_words:
            continue

        words.append(word)

    return words


def is_repeated_pdf_story(title, seen_word_sets, seen_exact_keys):
    words = duplicate_story_words(title)

    if not words:
        return False

    exact_key = " ".join(words[:12])

    if exact_key in seen_exact_keys:
        return True

    word_set = set(words)

    for old_set in seen_word_sets:
        if not old_set:
            continue

        overlap = len(word_set.intersection(old_set))
        smaller = min(len(word_set), len(old_set))

        if smaller <= 0:
            continue

        overlap_ratio = overlap / smaller

        # Strong duplicate rule:
        # 5 common important words and 70% similarity means same story.
        if overlap >= 5 and overlap_ratio >= 0.70:
            return True

        # For very short headlines, stricter rule.
        if smaller <= 6 and overlap >= 4 and overlap_ratio >= 0.80:
            return True

    return False


def remember_pdf_story(title, seen_word_sets, seen_exact_keys):
    words = duplicate_story_words(title)

    if not words:
        return

    seen_exact_keys.add(" ".join(words[:12]))
    seen_word_sets.append(set(words))

'''

if "def duplicate_story_words(title):" not in text:
    pos = text.find("def group_rows(")

    if pos == -1:
        raise SystemExit("Could not find group_rows function.")

    text = text[:pos] + duplicate_helper + "\n\n" + text[pos:]


# -------------------------------------------------
# 3. Replace group_rows with duplicate-aware version
# -------------------------------------------------
text = replace_function(
    text,
    "group_rows",
    r'''
def group_rows(rows):
    grouped = {category: [] for category in CATEGORY_ORDER}

    seen_urls = set()
    seen_word_sets = []
    seen_exact_keys = set()

    total_added = 0

    for row in rows:
        if total_added >= MAX_NEWS:
            break

        group = pdf_group_name(row["category"])

        if not group:
            continue

        title = strip_source_from_title(row["title"], row["source"])
        url = clean_text(row["url"])

        if url:
            clean_url = url.strip().lower()

            if clean_url in seen_urls:
                continue

        if is_repeated_pdf_story(title, seen_word_sets, seen_exact_keys):
            continue

        if url:
            seen_urls.add(url.strip().lower())

        remember_pdf_story(title, seen_word_sets, seen_exact_keys)

        grouped.setdefault(group, []).append(row)
        total_added += 1

    return {category: items for category, items in grouped.items() if items}
'''
)

path.write_text(text, encoding="utf-8")

print("PDF duplicate story removal added.")
print("PDF will keep only unique Gemini summarized stories.")
print("Maximum final PDF news:", 32)
print("Backup saved here:")
print(backup)



