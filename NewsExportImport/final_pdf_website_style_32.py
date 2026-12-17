from pathlib import Path
import re

path = Path(r"E:\Python project for bot\NewsExportImport\generate_pdf_from_sqlite.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_website_style_32_pdf.py")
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
# 1. Maximum 32 only
# -------------------------------------------------
text = re.sub(r"MAX_NEWS\s*=\s*\d+", "MAX_NEWS = 32", text)


# -------------------------------------------------
# 2. Only original 7 main newsbot categories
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


# -------------------------------------------------
# 3. Use only original 7 categories in PDF
# -------------------------------------------------
text = replace_function(
    text,
    "pdf_group_name",
    r'''
def pdf_group_name(category):
    category = clean_text(category)

    if category in ORIGINAL_7_CATEGORIES:
        return ORIGINAL_7_CATEGORIES[category]

    return ""
'''
)


# -------------------------------------------------
# 4. Add final 32-news Gemini hard lock and website-style helpers
# -------------------------------------------------
helper = r'''

def pdf_safe_row_get(row, name, default=""):
    try:
        if hasattr(row, "keys") and name in row.keys():
            return row[name]
    except Exception:
        pass

    return default


def format_published_for_pdf(value):
    value = clean_text(value)

    if not value:
        return ""

    for fmt in [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%d-%m-%Y %H:%M:%S",
        "%d-%m-%Y %H:%M",
        "%Y-%m-%d",
        "%d-%m-%Y",
    ]:
        try:
            dt = datetime.strptime(value[:19], fmt)
            return dt.strftime("%d-%m-%Y %H:%M")
        except Exception:
            pass

    return value


def final_check_text(value, title=""):
    value = clean_text(value)
    title = clean_text(title)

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

    if len(value.split()) < 10:
        return False

    return True


def final_title_words(title):
    title = clean_text(title).lower()
    title = re.sub(r"[^a-z0-9 ]+", " ", title)
    title = re.sub(r"\s+", " ", title).strip()

    stop_words = {
        "the", "a", "an", "of", "to", "in", "on", "for", "and", "or",
        "with", "from", "by", "at", "as", "is", "are", "was", "were",
        "will", "may", "could", "should", "news", "update", "updates",
        "latest", "report", "reports", "says", "said", "india", "indian"
    }

    return {
        word for word in title.split()
        if len(word) >= 3 and word not in stop_words
    }


def final_is_duplicate(row, seen_sets):
    words = final_title_words(row["title"])

    if not words:
        return False

    for old_words in seen_sets:
        overlap = len(words.intersection(old_words))
        smaller = min(len(words), len(old_words))

        if smaller <= 0:
            continue

        ratio = overlap / smaller

        if overlap >= 5 and ratio >= 0.70:
            return True

        if smaller <= 6 and overlap >= 4 and ratio >= 0.80:
            return True

    return False


def final_keep_only_main_newsbot_32(rows):
    allowed_categories = set(ORIGINAL_7_CATEGORIES.keys())

    cleaned_rows = []

    for row in rows:
        category = clean_text(row["category"])
        title = clean_text(row["title"])

        if category not in allowed_categories:
            continue

        summary = clean_text(row["summary"])
        trade_note = clean_text(row["trade_impact"])
        sez_note = clean_text(row["sez_relevance"])
        tap_note = clean_text(row["tap_relevance"])

        if not final_check_text(summary, title):
            continue

        if not final_check_text(trade_note, title):
            continue

        if not final_check_text(sez_note, title):
            continue

        if not final_check_text(tap_note, title):
            continue

        cleaned_rows.append(row)

    cleaned_rows.sort(
        key=lambda r: clean_text(r["published_date"]),
        reverse=True,
    )

    unique_rows = []
    seen_urls = set()
    seen_sets = []

    for row in cleaned_rows:
        if len(unique_rows) >= 32:
            break

        url = clean_text(row["url"]).lower()

        if url and url in seen_urls:
            continue

        if final_is_duplicate(row, seen_sets):
            continue

        if url:
            seen_urls.add(url)

        seen_sets.append(final_title_words(row["title"]))
        unique_rows.append(row)

    return unique_rows


def get_pdf_response_heading(row):
    # If your database has the Gemini short heading used on the website,
    # this will use it. It will not invent artificial PDF text.
    possible_fields = [
        "response_title",
        "summary_title",
        "gemini_title",
        "ai_title",
        "short_title",
        "news_heading",
        "display_title",
        "article_heading",
    ]

    main_title = clean_text(row["title"])

    for field in possible_fields:
        value = clean_text(pdf_safe_row_get(row, field, ""))

        if not value:
            continue

        if value.lower().strip() == main_title.lower().strip():
            continue

        if len(value.split()) > 18:
            continue

        try:
            if is_hash_like(value):
                continue
        except Exception:
            pass

        return value

    return ""

'''

if "def final_keep_only_main_newsbot_32(rows):" not in text:
    pos = text.find("def make_pdf(")

    if pos == -1:
        raise SystemExit("Could not find make_pdf function.")

    text = text[:pos] + helper + "\n\n" + text[pos:]


# -------------------------------------------------
# 5. Add optional Gemini heading columns if present in database
# -------------------------------------------------
if "optional_pdf_heading_cols" not in text:
    text = text.replace(
'''    raw_col = "raw_text" if "raw_text" in columns else "'' as raw_text"
''',
'''    raw_col = "raw_text" if "raw_text" in columns else "'' as raw_text"

    optional_pdf_heading_cols = []

    for optional_name in [
        "response_title",
        "summary_title",
        "gemini_title",
        "ai_title",
        "short_title",
        "news_heading",
        "display_title",
        "article_heading",
    ]:
        if optional_name in columns:
            optional_pdf_heading_cols.append(optional_name)
        else:
            optional_pdf_heading_cols.append(f"'' as {optional_name}")

    optional_cols = ",\\n            ".join(optional_pdf_heading_cols)
'''
    )

    text = text.replace(
'''            hashtags,
            {raw_col}
''',
'''            hashtags,
            {optional_cols},
            {raw_col}
'''
    )


# -------------------------------------------------
# 6. Use database Gemini fields only
# -------------------------------------------------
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


# -------------------------------------------------
# 7. Hard lock inside make_pdf also
# -------------------------------------------------
text = text.replace(
'''def make_pdf(rows, target_date):
    os.makedirs(PDF_OUTPUT_DIR, exist_ok=True)
''',
'''def make_pdf(rows, target_date):
    rows = final_keep_only_main_newsbot_32(rows)

    os.makedirs(PDF_OUTPUT_DIR, exist_ok=True)
'''
)


# -------------------------------------------------
# 8. Source / Published format like old good PDF
# -------------------------------------------------
old_meta_block = '''            meta_parts = []

            if source:
                meta_parts.append(f"Source: {source}")

            if published:
                meta_parts.append(f"Published: {published}")

            if meta_parts:
                one_news_story.append(Paragraph(clean_for_pdf(" | ".join(meta_parts)), meta_style))
'''

new_meta_block = '''            if source:
                one_news_story.append(Paragraph(clean_for_pdf("■ Source: " + source), meta_style))

            published_display = format_published_for_pdf(published)

            if published_display:
                one_news_story.append(Paragraph(clean_for_pdf("Published: " + published_display), meta_style))
'''

if old_meta_block in text:
    text = text.replace(old_meta_block, new_meta_block, 1)
else:
    print("Meta block not found. Source line may already be modified.")


# -------------------------------------------------
# 9. Replace PDF content block with website-style response format
# -------------------------------------------------
website_style_block = '''            hashtags = make_hashtags(row)

            if hashtags:
                one_news_story.append(Paragraph(clean_for_pdf("■ " + hashtags), hashtag_style))

            response_heading = get_pdf_response_heading(row)

            if response_heading:
                one_news_story.append(Paragraph(clean_for_pdf(response_heading), label_style))

            one_news_story.append(Paragraph(clean_for_pdf(make_summary(row)), body_style))

            one_news_story.append(Paragraph("Trade / Economic Impact", label_style))
            one_news_story.append(Paragraph(clean_for_pdf(make_trade_note(row)), body_style))

            one_news_story.append(Paragraph("SEZ / Industrial Relevance", label_style))
            one_news_story.append(Paragraph(clean_for_pdf(make_sez_note(row)), body_style))

            one_news_story.append(Paragraph("TAP Region/Relevance", label_style))
            one_news_story.append(Paragraph(clean_for_pdf(make_tap_note(row)), body_style))

            if url:
                one_news_story.append(
                    Paragraph(
                        f"Source Link: {make_clickable_source_link(url)}",
                        link_style,
                    )
                )

            one_news_story.append(Spacer(1, 12))'''

pattern = r'''            one_news_story\.append\(Paragraph\("Summary of this news", label_style\)\)[\s\S]*?            one_news_story\.append\(Spacer\(1, 12\)\)'''

new_text, count = re.subn(pattern, website_style_block, text, count=1)

if count == 0:
    print("Content block not found. Trying second method.")

    pattern2 = r'''            one_news_story\.append\(Paragraph\(clean_for_pdf\(make_summary\(row\)\), body_style\)\)[\s\S]*?            one_news_story\.append\(Spacer\(1, 12\)\)'''
    new_text, count = re.subn(pattern2, website_style_block, text, count=1)

if count == 0:
    print("Could not replace content block automatically.")
else:
    text = new_text


# -------------------------------------------------
# 10. Make total count impossible above 32
# -------------------------------------------------
text = text.replace(
    "total_news = sum(len(items) for items in grouped_news.values())",
    "total_news = min(sum(len(items) for items in grouped_news.values()), 32)",
)

text = text.replace("Quick Review Note", "Trade / Economic Impact")
text = text.replace("Trade Note", "Trade / Economic Impact")
text = text.replace("SEZ Note", "SEZ / Industrial Relevance")
text = text.replace("TAP Note", "TAP Region/Relevance")

text = text.replace(
    "End-of-day compilation of Gemini-summarised trade intelligence updates only.",
    "End-of-day compilation of main newsbot Gemini-summarised trade intelligence updates only."
)

text = text.replace(
    "End-of-day compilation of trade intelligence updates.",
    "End-of-day compilation of main newsbot Gemini-summarised trade intelligence updates only."
)

path.write_text(text, encoding="utf-8")

print("Website-style PDF format applied.")
print("PDF will contain maximum 32 unique main newsbot Gemini summarized news.")
print("Format: Source, Published, Hashtags, Gemini heading, Summary, Trade/Economic Impact, SEZ/Industrial Relevance, TAP Region/Relevance.")
print("Backup saved here:")
print(backup)



