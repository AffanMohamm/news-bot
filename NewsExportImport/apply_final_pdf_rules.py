from pathlib import Path
import re

path = Path(r"E:\Python project for bot\NewsExportImport\generate_pdf_from_sqlite.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_final_slot_dedup_rules.py")
backup.write_text(text, encoding="utf-8")


def replace_function(source, function_name, new_code):
    start = source.find(f"def {function_name}(")

    if start == -1:
        return source, False

    next_def = source.find("\ndef ", start + 1)

    if next_def == -1:
        next_def = len(source)

    return source[:start] + new_code.strip() + "\n\n" + source[next_def:], True


def replace_or_insert_function(source, function_name, new_code, before_function_name):
    source, replaced = replace_function(source, function_name, new_code)

    if replaced:
        return source

    before = source.find(f"def {before_function_name}(")

    if before == -1:
        return source + "\n\n" + new_code.strip() + "\n"

    return source[:before] + new_code.strip() + "\n\n" + source[before:]


# Fix datetime import for --yesterday support
text = text.replace("from datetime import datetime, timedelta, timedelta", "from datetime import datetime, timedelta")
text = text.replace("from datetime import datetime, timedelta", "from datetime import datetime, timedelta")
text = text.replace("from datetime import datetime\n", "from datetime import datetime, timedelta\n")

# Ensure Table imports for PDF table
text = text.replace(
    "from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether",
    "from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether, Table, TableStyle"
)

# Remove old duplicate constants if repeated
text = re.sub(r"MAX_NEWS\s*=\s*\d+", "MAX_NEWS = 30", text, count=1)

if "MORNING_NEWS_LIMIT" not in text:
    text = text.replace(
        "MAX_NEWS = 30",
        "MAX_NEWS = 30\nMORNING_NEWS_LIMIT = 15\nEVENING_NEWS_LIMIT = 30\nPDF_NEWS_LIMIT_OVERRIDE = None",
        1,
    )

limit_function = r'''
def current_pdf_news_limit():
    try:
        if PDF_NEWS_LIMIT_OVERRIDE:
            return int(PDF_NEWS_LIMIT_OVERRIDE)
    except Exception:
        pass

    try:
        current_hour = datetime.now(INDIA_TZ).hour
    except Exception:
        current_hour = datetime.now().hour

    # Morning run: 8 AM to 9 AM target = 15 unique news.
    # Afternoon run: 3 PM to 4 PM target = 30 unique news.
    if current_hour < 12:
        return MORNING_NEWS_LIMIT

    return EVENING_NEWS_LIMIT
'''

normalize_function = r'''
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
'''

canonical_url_function = r'''
def canonical_url_for_duplicate(url):
    url = clean_text(url).lower().strip()

    if not url:
        return ""

    url = url.split("#")[0]
    url = url.split("?")[0]
    url = url.replace("https://", "")
    url = url.replace("http://", "")
    url = url.replace("www.", "")
    url = url.rstrip("/")

    return url
'''

title_words_function = r'''
def title_words(title):
    title = normalize_duplicate_text(title)

    stop_words = {
        "the", "a", "an", "of", "to", "in", "on", "for", "and", "or",
        "with", "from", "by", "at", "as", "is", "are", "was", "were",
        "will", "may", "could", "should", "news", "update", "updates",
        "latest", "report", "reports", "says", "said", "india", "indian",
        "business", "trade", "economic", "economy", "export", "exports",
        "import", "imports", "global", "market", "markets", "company",
        "companies", "govt", "government", "minister", "union", "new",
        "deal", "agreement", "pact", "fta", "free", "claim", "benefits"
    }

    return {
        word for word in title.split()
        if len(word) >= 3 and word not in stop_words
    }
'''

summary_words_function = r'''
def summary_words_for_duplicate(summary):
    summary = normalize_duplicate_text(summary)

    stop_words = {
        "the", "a", "an", "of", "to", "in", "on", "for", "and", "or",
        "with", "from", "by", "at", "as", "is", "are", "was", "were",
        "will", "may", "could", "should", "this", "that", "these", "those",
        "india", "indian", "trade", "business", "businesses", "companies",
        "company", "export", "exports", "market", "markets", "global",
        "development", "update", "sez", "units", "mepz", "economic",
        "economy", "international", "growth", "support", "opportunities",
        "foreign", "domestic", "country", "countries", "partnership",
        "products", "goods", "business", "rules"
    }

    return {
        word for word in summary.split()
        if len(word) >= 4 and word not in stop_words
    }
'''

story_topic_function = r'''
def story_topic_key(row):
    title = normalize_duplicate_text(row["title"])
    summary = normalize_duplicate_text(row["summary"])
    hashtags = normalize_duplicate_text(row["hashtags"])

    combined = f" {title} {summary} {hashtags} "

    has_nz = (
        "new zealand" in combined
        or " nz " in combined
        or "luxon" in combined
        or "winston peters" in combined
    )

    has_uk = (
        "united kingdom" in combined
        or " uk " in combined
        or "britain" in combined
        or "british" in combined
        or "ceta" in combined
    )

    has_us = (
        "united states" in combined
        or " us " in combined
        or "america" in combined
        or "american" in combined
    )

    has_eu = (
        "european union" in combined
        or " eu " in combined
        or "france" in combined
        or "germany" in combined
    )

    has_fta = (
        "fta" in combined
        or "free trade agreement" in combined
        or "trade deal" in combined
        or "trade pact" in combined
        or "trade agreement" in combined
        or "ceta" in combined
    )

    # Strong repeated-topic locks based on your PDF errors.
    if has_nz and has_fta:
        return "cluster_india_new_zealand_fta"

    if has_us and has_fta:
        return "cluster_india_us_trade_talks"

    if has_uk and (
        has_fta
        or "rules of origin" in combined
        or "preferential tariff" in combined
        or "preferential tariffs" in combined
        or "duty benefit" in combined
        or "duty benefits" in combined
        or "duty free" in combined
        or "customs framework" in combined
    ):
        return "cluster_india_uk_ceta_rules_origin"

    if has_eu and (
        has_fta
        or "customs duty" in combined
        or "tariff" in combined
    ):
        return "cluster_india_eu_trade_customs"

    if (
        "dgft" in combined
        or "gtri" in combined
    ) and (
        "export clearance" in combined
        or "export clearances" in combined
        or "export delay" in combined
        or "export delays" in combined
        or "meeting curbs" in combined
        or "access" in combined
    ):
        return "cluster_dgft_export_clearance_delay"

    if (
        "sez reform" in combined
        or "sez regime" in combined
        or "sez 2" in combined
        or "special economic zone" in combined
        or "special economic zones" in combined
    ) and (
        "overhaul" in combined
        or "reform" in combined
        or "reforms" in combined
        or "policy" in combined
    ):
        return "cluster_sez_reform_policy"

    return ""
'''

exact_key_function = r'''
def exact_story_key(row):
    title = strip_source_from_title(row["title"], row["source"])
    words = sorted(title_words(title))

    if not words:
        return ""

    return " ".join(words[:14])
'''

make_seen_function = r'''
def make_seen_story(row):
    title = strip_source_from_title(row["title"], row["source"])
    summary = clean_text(row["summary"])

    return {
        "url": canonical_url_for_duplicate(row["url"]),
        "exact_key": exact_story_key(row),
        "topic_key": story_topic_key(row),
        "title_words": title_words(title),
        "summary_words": summary_words_for_duplicate(summary),
    }
'''

duplicate_function = r'''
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

        # 1. Same exact URL
        if current_url and old_url and current_url == old_url:
            return True

        # 2. Same important title words
        if current_exact_key and old_exact_key and current_exact_key == old_exact_key:
            return True

        # 3. Same known repeated topic cluster
        if current_topic_key and old_topic_key and current_topic_key == old_topic_key:
            return True

        # 4. Similar title from different source
        if current_title_words and old_title_words:
            title_overlap = len(current_title_words.intersection(old_title_words))
            title_smaller = min(len(current_title_words), len(old_title_words))

            if title_smaller > 0:
                title_ratio = title_overlap / title_smaller

                if title_overlap >= 5 and title_ratio >= 0.58:
                    return True

                if title_smaller <= 6 and title_overlap >= 4 and title_ratio >= 0.68:
                    return True

        # 5. Similar Gemini summary
        if current_summary_words and old_summary_words:
            summary_overlap = len(current_summary_words.intersection(old_summary_words))
            summary_smaller = min(len(current_summary_words), len(old_summary_words))

            if summary_smaller > 0:
                summary_ratio = summary_overlap / summary_smaller

                if summary_overlap >= 8 and summary_ratio >= 0.48:
                    return True

    return False
'''

irrelevant_function = r'''
def is_irrelevant_for_pdf(row):
    title = normalize_duplicate_text(row["title"])
    summary = normalize_duplicate_text(row["summary"])
    category = normalize_duplicate_text(row["category"])

    combined = f" {title} {summary} {category} "

    hard_block = [
        "movie",
        "cinema",
        "celebrity",
        "cricket",
        "football",
        "horoscope",
        "lottery",
        "gaming",
        "fashion show",
        "recipe",
        "astrology",
    ]

    for item in hard_block:
        if item in combined:
            return True

    trade_relevance_words = [
        "trade", "export", "import", "fta", "tariff", "customs", "duty",
        "sez", "manufacturing", "industry", "industrial", "logistics",
        "supply chain", "port", "cargo", "investment", "policy",
        "compliance", "economy", "finance", "rupee", "crude", "oil",
        "semiconductor", "electronics", "textile", "pharma", "leather",
        "msme", "infrastructure", "digital", "ai", "energy",
        "tamil nadu", "andhra", "puducherry", "mepz", "tap region",
        "electric vehicle", "ev", "power", "lng", "gold", "steel",
        "cybersecurity", "ransomware",
    ]

    for word in trade_relevance_words:
        if word in combined:
            return False

    return True
'''

filter_function = r'''
def filter_main_gemini_rows(rows):
    allowed_categories = set(ORIGINAL_7_CATEGORIES.keys())

    good_rows = []

    for row in rows:
        category = clean_text(row["category"])
        title = clean_text(row["title"])

        if category not in allowed_categories:
            continue

        if is_irrelevant_for_pdf(row):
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
    removed_duplicates = []
    limit = current_pdf_news_limit()

    for row in good_rows:
        if is_duplicate_story(row, seen_stories):
            removed_duplicates.append(clean_text(row["title"]))
            continue

        seen_stories.append(make_seen_story(row))
        unique_rows.append(row)

        if len(unique_rows) >= limit:
            break

    try:
        log_path = Path(r"E:\Python project for bot\NewsExportImport\pdf_duplicate_removed_log.txt")
        with open(log_path, "w", encoding="utf-8") as f:
            f.write("Duplicate / repeated stories removed from PDF:\n\n")
            for item in removed_duplicates:
                f.write("- " + item + "\n")
    except Exception:
        pass

    return unique_rows
'''

main_function = r'''
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--date")
    parser.add_argument("--yesterday", action="store_true")
    parser.add_argument("--slot", choices=["morning", "evening"], default="")
    parser.add_argument("--morning", action="store_true")
    parser.add_argument("--evening", action="store_true")
    args = parser.parse_args()

    global PDF_NEWS_LIMIT_OVERRIDE

    if args.morning or args.slot == "morning":
        PDF_NEWS_LIMIT_OVERRIDE = MORNING_NEWS_LIMIT
    elif args.evening or args.slot == "evening":
        PDF_NEWS_LIMIT_OVERRIDE = EVENING_NEWS_LIMIT
    else:
        PDF_NEWS_LIMIT_OVERRIDE = None

    target_date = datetime.now(INDIA_TZ).strftime("%Y-%m-%d")

    if args.date:
        target_date = args.date

    if args.yesterday:
        target_date = (datetime.now(INDIA_TZ) - timedelta(days=1)).strftime("%Y-%m-%d")

    rows = fetch_rows()
    rows = filter_main_gemini_rows(rows)

    if not rows:
        print("No valid unique main newsbot Gemini summarized records found.")
        return

    pdf_path = make_pdf(rows, target_date)

    print("PDF created successfully:")
    print(pdf_path)
    print("PDF slot limit:", current_pdf_news_limit())
    print("Total unique PDF news items:", len(rows))
    print("Duplicate removed log:")
    print(r"E:\Python project for bot\NewsExportImport\pdf_duplicate_removed_log.txt")

    try:
        os.startfile(PDF_OUTPUT_DIR)
    except Exception:
        pass
'''

for name, code, before in [
    ("current_pdf_news_limit", limit_function, "normalize_duplicate_text"),
    ("normalize_duplicate_text", normalize_function, "canonical_url_for_duplicate"),
    ("canonical_url_for_duplicate", canonical_url_function, "title_words"),
    ("title_words", title_words_function, "summary_words_for_duplicate"),
    ("summary_words_for_duplicate", summary_words_function, "story_topic_key"),
    ("story_topic_key", story_topic_function, "exact_story_key"),
    ("exact_story_key", exact_key_function, "make_seen_story"),
    ("make_seen_story", make_seen_function, "is_duplicate_story"),
    ("is_duplicate_story", duplicate_function, "build_select_query"),
    ("is_irrelevant_for_pdf", irrelevant_function, "filter_main_gemini_rows"),
    ("filter_main_gemini_rows", filter_function, "group_rows"),
    ("main", main_function, "__main__"),
]:
    text = replace_or_insert_function(text, name, code, before)

path.write_text(text, encoding="utf-8")

print("Final PDF duplicate and slot rule patch applied.")
print("Morning PDF: maximum 15 unique news.")
print("Evening PDF: maximum 30 unique news.")
print("Duplicate same-topic stories will be removed.")
print("Backup saved here:")
print(backup)



