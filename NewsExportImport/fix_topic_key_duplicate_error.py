from pathlib import Path

path = Path(r"E:\Python project for bot\NewsExportImport\generate_pdf_from_sqlite.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_topic_key_error_fix.py")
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


text = replace_function(
    text,
    "make_seen_story",
    r'''
def make_seen_story(row):
    title = strip_source_from_title(row["title"], row["source"])
    summary = clean_text(row["summary"])

    try:
        url_key = canonical_url_for_duplicate(row["url"])
    except Exception:
        url_key = clean_text(row["url"]).lower().strip()

    try:
        exact_key_value = exact_story_key(row)
    except Exception:
        exact_key_value = ""

    try:
        topic_key_value = story_topic_key(row)
    except Exception:
        topic_key_value = ""

    try:
        title_word_set = title_words(title)
    except Exception:
        title_word_set = set()

    try:
        summary_word_set = summary_words_for_duplicate(summary)
    except Exception:
        summary_word_set = set()

    return {
        "url": url_key,
        "exact_key": exact_key_value,
        "topic_key": topic_key_value,
        "title_words": title_word_set,
        "summary_words": summary_word_set,
    }
'''
)


text = replace_function(
    text,
    "is_duplicate_story",
    r'''
def is_duplicate_story(row, seen_stories):
    current = make_seen_story(row)

    current_url = current.get("url", "")
    current_exact_key = current.get("exact_key", "")
    current_topic_key = current.get("topic_key", "")
    current_title_words = current.get("title_words", set())
    current_summary_words = current.get("summary_words", set())

    for old in seen_stories:
        if not isinstance(old, dict):
            continue

        old_url = old.get("url", "")
        old_exact_key = old.get("exact_key", "")
        old_topic_key = old.get("topic_key", "")
        old_title_words = old.get("title_words", set())
        old_summary_words = old.get("summary_words", set())

        # 1. Same URL
        if current_url and old_url and current_url == old_url:
            return True

        # 2. Same exact important title words
        if current_exact_key and old_exact_key and current_exact_key == old_exact_key:
            return True

        # 3. Same topic key, like repeated India-New Zealand FTA / India-UK FTA stories
        if current_topic_key and old_topic_key and current_topic_key == old_topic_key:
            return True

        # 4. Similar title
        if current_title_words and old_title_words:
            title_overlap = len(current_title_words.intersection(old_title_words))
            title_smaller = min(len(current_title_words), len(old_title_words))

            if title_smaller > 0:
                title_ratio = title_overlap / title_smaller

                if title_overlap >= 5 and title_ratio >= 0.60:
                    return True

                if title_smaller <= 6 and title_overlap >= 4 and title_ratio >= 0.70:
                    return True

        # 5. Similar summary
        if current_summary_words and old_summary_words:
            summary_overlap = len(current_summary_words.intersection(old_summary_words))
            summary_smaller = min(len(current_summary_words), len(old_summary_words))

            if summary_smaller > 0:
                summary_ratio = summary_overlap / summary_smaller

                if summary_overlap >= 8 and summary_ratio >= 0.50:
                    return True

    return False
'''
)

path.write_text(text, encoding="utf-8")

print("topic_key duplicate error fixed.")
print("Duplicate checking is now safe.")
print("Backup saved here:")
print(backup)



