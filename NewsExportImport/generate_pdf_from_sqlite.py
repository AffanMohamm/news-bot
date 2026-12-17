import argparse
import html
import os
import re
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether, Table, TableStyle, Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas


DB_PATH = Path(r"E:\Python project for bot\NewsExportImport\data\trade_news.db")

PDF_OUTPUT_DIR = Path(
    r"E:\Python project for bot\NewsExportImport\NewsBotOutput"
)

INDIA_TZ = ZoneInfo("Asia/Kolkata")
MAX_NEWS = 30
MORNING_NEWS_LIMIT = 15
EVENING_NEWS_LIMIT = 30
PDF_NEWS_LIMIT_OVERRIDE = None

ORIGINAL_7_CATEGORIES = {
    "📊 TRADE UPDATES": "TRADE UPDATES",
    "🚚 LOGISTICS & INDUSTRIAL": "LOGISTICS & INDUSTRIAL",
    "🏭 MANUFACTURING & INDUSTRY": "MANUFACTURING & INDUSTRY",
    "📜 POLICY & COMPLIANCE": "POLICY & COMPLIANCE",
    "💰 ECONOMY & FINANCE": "ECONOMY & FINANCE",
    "📊 SEZ UPDATES": "SEZ UPDATES",
    "🌐 GLOBAL & EMERGING TRADE": "GLOBAL & EMERGING TRADE",
}

CATEGORY_ORDER = [
    "TRADE UPDATES",
    "LOGISTICS & INDUSTRIAL",
    "MANUFACTURING & INDUSTRY",
    "POLICY & COMPLIANCE",
    "ECONOMY & FINANCE",
    "SEZ UPDATES",
    "GLOBAL & EMERGING TRADE",
]

FONT_REGULAR = "Helvetica"
FONT_BOLD = "Helvetica-Bold"


def setup_fonts():
    global FONT_REGULAR, FONT_BOLD

    candidates = [
        (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf", "ArialCustom", "ArialCustomBold"),
        (r"C:\Windows\Fonts\calibri.ttf", r"C:\Windows\Fonts\calibrib.ttf", "CalibriCustom", "CalibriCustomBold"),
    ]

    for regular_path, bold_path, regular_name, bold_name in candidates:
        try:
            if Path(regular_path).exists() and Path(bold_path).exists():
                pdfmetrics.registerFont(TTFont(regular_name, regular_path))
                pdfmetrics.registerFont(TTFont(bold_name, bold_path))
                FONT_REGULAR = regular_name
                FONT_BOLD = bold_name
                return
        except Exception:
            pass


setup_fonts()


def clean_text(value):
    if value is None:
        return ""

    value = str(value)
    value = value.replace("₹", "Rs. ")
    value = value.replace("■", "Rs. ")
    value = value.replace("\u20b9", "Rs. ")
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def clean_for_pdf(value):
    value = clean_text(value)
    value = re.sub(r"[\U00010000-\U0010ffff]", "", value)
    return html.escape(value)


def is_hash_like(value):
    value = clean_text(value)
    return bool(re.fullmatch(r"[a-fA-F0-9]{16,64}", value))


def strip_source_from_title(title, source=""):
    title = clean_text(title)
    source = clean_text(source)

    if source:
        title = re.sub(rf"\s+-\s+{re.escape(source)}\s*$", "", title, flags=re.I)
        title = re.sub(rf"\s+{re.escape(source)}\s*$", "", title, flags=re.I)

    title = re.sub(r"\s+-\s+[A-Za-z0-9 .&|/-]{2,80}$", "", title)
    title = re.sub(r"\s+", " ", title).strip()

    return title


def format_date(value):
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


def is_real_gemini_text(value, title=""):
    value = clean_text(value)
    title = clean_text(title)

    if not value:
        return False

    if is_hash_like(value):
        return False

    low = value.lower()

    bad_phrases = [
        "not available",
        "summary not available",
        "quick review note",
        "review for india-level",
        "review for tariff change",
        "review for tamil nadu",
        "review the source",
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

    if len(value.split()) < 8:
        return False

    return True


def get_optional_value(row, possible_names):
    for name in possible_names:
        try:
            if name in row.keys():
                value = clean_text(row[name])
                if value:
                    return value
        except Exception:
            pass

    return ""


def get_gemini_heading(row):
    title = clean_text(row["title"])

    heading = get_optional_value(
        row,
        [
            "response_title",
            "summary_title",
            "gemini_title",
            "gemini_heading",
            "ai_title",
            "short_title",
            "news_heading",
            "display_title",
            "article_heading",
        ],
    )

    if not heading:
        return ""

    if heading.lower().strip() == title.lower().strip():
        return ""

    if len(heading.split()) > 18:
        return ""

    if is_hash_like(heading):
        return ""

    return heading


def pdf_group_name(category):
    category = clean_text(category)
    return ORIGINAL_7_CATEGORIES.get(category, "")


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
    url = url.replace("https://", "")
    url = url.replace("http://", "")
    url = url.replace("www.", "")
    url = url.rstrip("/")

    return url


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
        "companies", "govt", "government", "minister", "union", "new",
        "deal", "agreement", "pact", "fta", "free", "claim", "benefits"
    }

    return {
        word for word in title.split()
        if len(word) >= 3 and word not in stop_words
    }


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


def exact_story_key(row):
    title = strip_source_from_title(row["title"], row["source"])
    words = sorted(title_words(title))

    if not words:
        return ""

    return " ".join(words[:14])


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



def build_select_query(columns):
    required = [
        "title",
        "source",
        "category",
        "published_date",
        "url",
        "summary",
        "trade_impact",
        "sez_relevance",
        "tap_relevance",
        "hashtags",
    ]

    optional = [
        "response_title",
        "summary_title",
        "gemini_title",
        "gemini_heading",
        "ai_title",
        "short_title",
        "news_heading",
        "display_title",
        "article_heading",
    ]

    select_parts = []

    for col in required:
        if col in columns:
            select_parts.append(col)
        else:
            select_parts.append(f"'' AS {col}")

    for col in optional:
        if col in columns:
            select_parts.append(col)
        else:
            select_parts.append(f"'' AS {col}")

    return ",\n            ".join(select_parts)


def fetch_rows():
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    columns = [row[1] for row in conn.execute("PRAGMA table_info(articles)").fetchall()]
    select_cols = build_select_query(columns)

    query = f"""
        SELECT
            {select_cols}
        FROM articles
        ORDER BY
            CASE
                WHEN published_date IS NULL OR published_date = '' THEN '1900-01-01'
                ELSE published_date
            END DESC
        LIMIT 1000
    """

    rows = conn.execute(query).fetchall()
    conn.close()

    return rows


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


def group_rows(rows):
    grouped = {category: [] for category in CATEGORY_ORDER}

    for row in rows:
        group = pdf_group_name(row["category"])

        if group:
            grouped[group].append(row)

    return {category: items for category, items in grouped.items() if items}


def make_clickable_source_link(url):
    url = clean_text(url).rstrip(".,)")
    escaped_url = html.escape(url, quote=True)
    return f'<a href="{escaped_url}">Click here to open source</a>'


def draw_page_border(canvas: Canvas, doc):
    width, height = A4

    canvas.saveState()

    canvas.setFillColor(colors.HexColor("#F7FAFD"))
    canvas.rect(0, 0, width, height, fill=1, stroke=0)

    canvas.setStrokeColor(colors.HexColor("#12355B"))
    canvas.setLineWidth(2)
    canvas.rect(18, 18, width - 36, height - 36)

    canvas.setStrokeColor(colors.HexColor("#D9A441"))
    canvas.setLineWidth(1)
    canvas.rect(25, 25, width - 50, height - 50)

    canvas.setFillColor(colors.HexColor("#12355B"))
    canvas.rect(18, height - 42, width - 36, 24, fill=1, stroke=0)

    canvas.setFont(FONT_BOLD, 8)
    canvas.setFillColor(colors.white)
    canvas.drawCentredString(width / 2, height - 34, "MEPZ DAILY TRADE INTELLIGENCE")

    # Footer kept below border, smaller, so it does not touch the border line.
    canvas.setFont(FONT_REGULAR, 7)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawCentredString(width / 2, 8, "Generated by MEPZ Trade Intelligence News Bot")

    canvas.restoreState()


def make_pdf(rows, target_date):
    os.makedirs(PDF_OUTPUT_DIR, exist_ok=True)

    pdf_path = PDF_OUTPUT_DIR / f"Trade_News_{target_date}.pdf"
    grouped = group_rows(rows)
    total_news = sum(len(items) for items in grouped.values())

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "TitleStyle",
        parent=styles["Title"],
        fontName=FONT_BOLD,
        fontSize=21,
        leading=25,
        textColor=colors.HexColor("#12355B"),
        alignment=TA_CENTER,
        spaceAfter=8,
        wordWrap="CJK",
        splitLongWords=True,
    )

    date_style = ParagraphStyle(
        "DateStyle",
        parent=styles["Normal"],
        fontName=FONT_REGULAR,
        fontSize=10.5,
        leading=14,
        alignment=TA_CENTER,
        spaceAfter=12,
        wordWrap="CJK",
        splitLongWords=True,
    )

    category_style = ParagraphStyle(
        "CategoryStyle",
        parent=styles["Normal"],
        fontName=FONT_BOLD,
        fontSize=14,
        leading=17,
        textColor=colors.white,
        backColor=colors.HexColor("#12355B"),
        borderPadding=7,
        spaceBefore=12,
        spaceAfter=9,
        wordWrap="CJK",
        splitLongWords=True,
    )

    news_title_style = ParagraphStyle(
        "NewsTitleStyle",
        parent=styles["Normal"],
        fontName=FONT_BOLD,
        fontSize=11.2,
        leading=15,
        textColor=colors.HexColor("#12355B"),
        spaceBefore=7,
        spaceAfter=5,
        wordWrap="CJK",
        splitLongWords=True,
    )

    meta_style = ParagraphStyle(
        "MetaStyle",
        parent=styles["Normal"],
        fontName=FONT_REGULAR,
        fontSize=9.3,
        leading=12.5,
        textColor=colors.HexColor("#333333"),
        spaceAfter=3,
        wordWrap="CJK",
        splitLongWords=True,
    )

    hashtag_style = ParagraphStyle(
        "HashtagStyle",
        parent=styles["Normal"],
        fontName=FONT_BOLD,
        fontSize=9.5,
        leading=13.2,
        textColor=colors.HexColor("#12355B"),
        spaceAfter=6,
        wordWrap="CJK",
        splitLongWords=True,
    )

    heading_style = ParagraphStyle(
        "HeadingStyle",
        parent=styles["Normal"],
        fontName=FONT_BOLD,
        fontSize=11.4,
        leading=15,
        textColor=colors.HexColor("#111111"),
        spaceBefore=5,
        spaceAfter=4,
        wordWrap="CJK",
        splitLongWords=True,
    )

    label_style = ParagraphStyle(
        "LabelStyle",
        parent=styles["Normal"],
        fontName=FONT_BOLD,
        fontSize=10.7,
        leading=14.5,
        textColor=colors.HexColor("#12355B"),
        spaceBefore=7,
        spaceAfter=3,
        wordWrap="CJK",
        splitLongWords=True,
    )

    body_style = ParagraphStyle(
        "BodyStyle",
        parent=styles["Normal"],
        fontName=FONT_REGULAR,
        fontSize=10.2,
        leading=14.6,
        textColor=colors.HexColor("#111111"),
        spaceAfter=5,
        wordWrap="CJK",
        splitLongWords=True,
    )

    link_style = ParagraphStyle(
        "LinkStyle",
        parent=styles["Normal"],
        fontName=FONT_BOLD,
        fontSize=9.7,
        leading=13.2,
        textColor=colors.HexColor("#0056B3"),
        spaceAfter=10,
        wordWrap="CJK",
        splitLongWords=True,
    )

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=42,
        rightMargin=42,
        topMargin=52,
        bottomMargin=38,
    )

    story = []

    display_date = datetime.now(INDIA_TZ).strftime("%d %B %Y")

    try:
        display_date = datetime.strptime(target_date, "%Y-%m-%d").strftime("%d %B %Y")
    except Exception:
        pass

    story.append(Paragraph("Daily Trade Intelligence News", title_style))
    story.append(Paragraph(f"News Date: {display_date}", date_style))
    story.append(
        Paragraph(
            f"End-of-day compilation of main newsbot Gemini-summarised trade intelligence updates only. Total news items: {total_news}.",
            body_style,
        )
    )

    # Category count table at the beginning
    count_table_data = [["Category", "News Count"]]

    for count_category in CATEGORY_ORDER:
        count_items = grouped.get(count_category, [])
        if count_items:
            count_table_data.append([count_category, str(len(count_items))])

    if len(count_table_data) > 1:
        count_table = Table(count_table_data, colWidths=[360, 90])
        count_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#12355B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), FONT_BOLD),
                    ("FONTNAME", (0, 1), (-1, -1), FONT_REGULAR),
                    ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                    ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#D9A441")),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#FFFFFF")),
                    ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#111111")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("ALIGN", (1, 1), (1, -1), "CENTER"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )

        story.append(Spacer(1, 8))
        story.append(count_table)
        story.append(Spacer(1, 14))


    for category in CATEGORY_ORDER:
        items = grouped.get(category, [])

        if not items:
            continue

        story.append(Paragraph(clean_for_pdf(category), category_style))

        for index, row in enumerate(items, start=1):
            block = []

            title = strip_source_from_title(row["title"], row["source"])
            source = clean_text(row["source"])
            published = format_date(row["published_date"])
            hashtags = clean_text(row["hashtags"])
            heading = get_gemini_heading(row)
            url = clean_text(row["url"])

            block.append(Paragraph(f"{index}. {clean_for_pdf(title)}", news_title_style))

            if source:
                block.append(Paragraph(clean_for_pdf(f"Source: {source}"), meta_style))

            if published:
                block.append(Paragraph(clean_for_pdf(f"Published: {published}"), meta_style))

            if hashtags:
                block.append(Paragraph(clean_for_pdf(hashtags), hashtag_style))

            if heading:
                block.append(Paragraph(clean_for_pdf(heading), heading_style))

            block.append(Paragraph(clean_for_pdf(row["summary"]), body_style))

            block.append(Paragraph("Trade / Economic Impact", label_style))
            block.append(Paragraph(clean_for_pdf(row["trade_impact"]), body_style))

            block.append(Paragraph("SEZ / Industrial Relevance", label_style))
            block.append(Paragraph(clean_for_pdf(row["sez_relevance"]), body_style))

            block.append(Paragraph("TAP Region/Relevance", label_style))
            block.append(Paragraph(clean_for_pdf(row["tap_relevance"]), body_style))

            if url:
                block.append(
                    Paragraph(
                        f"Source Link: {make_clickable_source_link(url)}",
                        link_style,
                    )
                )

            block.append(Spacer(1, 8))
            story.append(KeepTogether(block))

    doc.build(story, onFirstPage=draw_page_border, onLaterPages=draw_page_border)

    return pdf_path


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




