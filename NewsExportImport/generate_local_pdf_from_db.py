from pathlib import Path
from datetime import datetime
import sqlite3
import argparse
import re
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether, Table, TableStyle

DB_PATH = Path(r"E:\Python project for bot\NewsExportImport\data\trade_news.db")
OUTPUT_DIR = Path(r"E:\Python project for bot\NewsExportImport\NewsBotOutput")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

NAVY = colors.HexColor("#12355B")
GOLD = colors.HexColor("#d9a441")
LINK_BLUE = colors.HexColor("#006699")

CATEGORY_ORDER = [
    "TRADE UPDATES",
    "LOGISTICS & INDUSTRIAL",
    "MANUFACTURING & INDUSTRY",
    "POLICY & COMPLIANCE",
    "ECONOMY & FINANCE",
    "SEZ UPDATES",
    "GLOBAL & EMERGING TRADE",
]


def clean(value):
    if value is None:
        return ""
    value = str(value)
    replacements = {
        "Ã¢â€“": "",
        "â– ": "",
        "Ã¢â‚¬â„¢": "'",
        "Ã¢â‚¬Ëœ": "'",
        "Ã¢â‚¬Å“": '"',
        "Ã¢â‚¬Â": '"',
        "Ã¢â‚¬â€œ": "-",
        "Ã¢â‚¬â€": "-",
        "â€“": "-",
        "â€”": "-",
        "â€œ": '"',
        "â€": '"',
        "â€˜": "'",
        "â€™": "'",
        "\u00a0": " ",
    }
    for old, new in replacements.items():
        value = value.replace(old, new)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def safe(value):
    return escape(clean(value))


def short_text(value, max_chars=520):
    value = clean(value)
    if len(value) <= max_chars:
        return value
    return value[:max_chars].rsplit(" ", 1)[0] + "..."


def pick(row, columns, names):
    for name in names:
        if name in columns:
            return clean(row[name])
    return ""


def normalize_category(value):
    value = clean(value).upper()
    if "LOGISTICS" in value:
        return "LOGISTICS & INDUSTRIAL"
    if "MANUFACTURING" in value:
        return "MANUFACTURING & INDUSTRY"
    if "POLICY" in value or "COMPLIANCE" in value:
        return "POLICY & COMPLIANCE"
    if "ECONOMY" in value or "FINANCE" in value:
        return "ECONOMY & FINANCE"
    if "SEZ" in value:
        return "SEZ UPDATES"
    if "GLOBAL" in value or "EMERGING" in value:
        return "GLOBAL & EMERGING TRADE"
    if "TRADE" in value:
        return "TRADE UPDATES"
    return value if value else "TRADE UPDATES"




def smart_category_name(value):
    value = clean(value)
    if not value:
        return ""

    value = value.replace("_", " ")
    value = value.replace("/", " / ")
    value = value.replace("-", " - ")
    value = re.sub(r"\s+", " ", value).strip()

    acronyms = {
        "FTA", "EU", "UK", "US", "MEPZ", "TAP", "SEZ", "DGFT", "CEPA", "CETA",
        "GST", "IGST", "EOU", "DTA", "FTWZ"
    }

    words = []
    for word in value.split(" "):
        clean_word = word.strip()
        if not clean_word:
            continue

        upper_word = clean_word.upper()

        if upper_word in acronyms:
            words.append(upper_word)
        elif clean_word in ["-", "/", "&"]:
            words.append(clean_word)
        else:
            words.append(clean_word[:1].upper() + clean_word[1:].lower())

    final = " ".join(words)
    final = final.replace(" - ", " - ")
    final = final.replace(" / ", " / ")
    return final


def raw_category_for_count(row, columns):
    raw = pick(row, columns, ["category", "news_category", "desk", "section"])
    if raw:
        return smart_category_name(raw)

    normalized = normalize_category(raw)
    return smart_category_name(normalized)


def duplicate_normalize(value):
    value = clean(value).lower()
    value = value.replace("u.k.", "uk").replace("u.s.", "us").replace("e.u.", "eu")
    value = value.replace("&", " and ")
    value = re.sub(r"https?://\S+", " ", value)
    value = re.sub(r"[^a-z0-9 ]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def canonical_url(value):
    value = clean(value).lower()
    if not value:
        return ""
    value = value.split("#")[0].split("?")[0]
    value = value.replace("https://", "").replace("http://", "").replace("www.", "")
    return value.rstrip("/")


def strip_source_suffix(title, source):
    title = clean(title)
    source = clean(source)
    if source and title.lower().endswith((" - " + source).lower()):
        title = title[:-(len(source) + 3)].strip()
    return title


def important_words(value):
    value = duplicate_normalize(value)
    stop = {
        "the", "and", "for", "with", "from", "this", "that", "into", "will",
        "news", "says", "said", "india", "indian", "trade", "export", "exports",
        "import", "imports", "business", "market", "markets", "global", "new",
        "latest", "update", "updates", "mepz", "sez", "tap", "region",
        "government", "minister", "agreement", "deal", "pact", "fta", "free",
        "economic", "economy", "policy", "source", "today", "comes", "come",
        "financial", "express", "times", "india"
    }
    return {w for w in value.split() if len(w) >= 4 and w not in stop}


def best_summary(row, columns, title):
    candidates = [
        pick(row, columns, ["summary"]),
        pick(row, columns, ["gemini_summary"]),
        pick(row, columns, ["short_summary"]),
        pick(row, columns, ["ai_summary"]),
        pick(row, columns, ["description"]),
        pick(row, columns, ["content"]),
    ]
    title_norm = duplicate_normalize(title)
    for item in candidates:
        item = clean(item)
        item_norm = duplicate_normalize(item)
        if len(item_norm) < 60:
            continue
        if item_norm == title_norm:
            continue
        if item_norm in title_norm or title_norm in item_norm:
            continue
        return item
    return ""


def complete_sections(row, columns):
    title = pick(row, columns, ["title", "headline", "name"])
    summary = best_summary(row, columns, title)
    trade = pick(row, columns, ["trade_impact", "impact"])
    sez = pick(row, columns, ["sez_relevance", "industrial_relevance"])
    tap = pick(row, columns, ["tap_relevance", "region_relevance"])

    if not summary:
        return False, "missing proper summary"
    if len(duplicate_normalize(trade)) < 50:
        return False, "missing Trade / Economic Impact"
    if len(duplicate_normalize(sez)) < 50:
        return False, "missing SEZ / Industrial Relevance"
    if len(duplicate_normalize(tap)) < 50:
        return False, "missing TAP Region/Relevance"

    return True, ""


def story_family(row, columns):
    title = pick(row, columns, ["title", "headline", "name"])
    source = pick(row, columns, ["source", "publisher", "source_name"])
    summary = best_summary(row, columns, title)
    category = pick(row, columns, ["category", "news_category", "desk", "section"])
    hashtags = pick(row, columns, ["hashtags", "tags"])
    title = strip_source_suffix(title, source)

    text = duplicate_normalize(" ".join([title, summary, category, hashtags]))

    has_fta = "fta" in text or "free trade agreement" in text or "trade agreement" in text or "trade deal" in text or "trade pact" in text or "ceta" in text

    if has_fta and ("india uk" in text or "uk india" in text or "ceta" in text or "britain" in text or "british" in text):
        return "ONE_ONLY_INDIA_UK_FTA_CETA"
    if has_fta and ("india eu" in text or "eu india" in text or "european union" in text or "euratex" in text):
        return "ONE_ONLY_INDIA_EU_FTA"
    if has_fta and ("india new zealand" in text or "new zealand india" in text or "luxon" in text):
        return "ONE_ONLY_INDIA_NEW_ZEALAND_FTA"
    if "dgft" in text and ("certificate" in text or "origin" in text or "coo" in text):
        return "ONE_ONLY_DGFT_CERTIFICATE_OF_ORIGIN"
    if "forced labour" in text or "forced labor" in text:
        return "ONE_ONLY_FORCED_LABOUR_IMPORT_POLICY"
    if "niryat disha" in text:
        return "ONE_ONLY_NIRYAT_DISHA_EXPORT_BRANDING"
    if "polymatech" in text or "semiconductor sez" in text:
        return "ONE_ONLY_SEMICONDUCTOR_SEZ"

    return ""


def is_duplicate(row, columns, seen):
    title = pick(row, columns, ["title", "headline", "name"])
    source = pick(row, columns, ["source", "publisher", "source_name"])
    summary = best_summary(row, columns, title)
    category = pick(row, columns, ["category", "news_category", "desk", "section"])
    hashtags = pick(row, columns, ["hashtags", "tags"])

    title = strip_source_suffix(title, source)
    url = canonical_url(pick(row, columns, ["url", "link", "source_url"]))
    family = story_family(row, columns)
    title_words = important_words(title)
    content_words = important_words(" ".join([title, summary, category, hashtags]))

    for old in seen:
        if url and old["url"] and url == old["url"]:
            return True, "same URL"
        if family and old["family"] and family == old["family"]:
            return True, "same story family: " + family

        if title_words and old["title_words"]:
            overlap = len(title_words.intersection(old["title_words"]))
            smaller = min(len(title_words), len(old["title_words"]))
            if smaller and overlap >= 4 and overlap / smaller >= 0.55:
                return True, "similar headline"

        if content_words and old["content_words"]:
            overlap = len(content_words.intersection(old["content_words"]))
            smaller = min(len(content_words), len(old["content_words"]))
            if smaller and overlap >= 7 and overlap / smaller >= 0.45:
                return True, "similar content"

    return False, ""


def seen_item(row, columns):
    title = pick(row, columns, ["title", "headline", "name"])
    source = pick(row, columns, ["source", "publisher", "source_name"])
    summary = best_summary(row, columns, title)
    category = pick(row, columns, ["category", "news_category", "desk", "section"])
    hashtags = pick(row, columns, ["hashtags", "tags"])
    title = strip_source_suffix(title, source)

    return {
        "url": canonical_url(pick(row, columns, ["url", "link", "source_url"])),
        "family": story_family(row, columns),
        "title_words": important_words(title),
        "content_words": important_words(" ".join([title, summary, category, hashtags])),
    }


def quality_score(row, columns):
    title = pick(row, columns, ["title", "headline", "name"])
    score = 0
    if title:
        score += 2
    if pick(row, columns, ["source", "publisher", "source_name"]):
        score += 1
    if pick(row, columns, ["url", "link", "source_url"]):
        score += 1
    if best_summary(row, columns, title):
        score += 5
    if pick(row, columns, ["trade_impact", "impact"]):
        score += 4
    if pick(row, columns, ["sez_relevance", "industrial_relevance"]):
        score += 4
    if pick(row, columns, ["tap_relevance", "region_relevance"]):
        score += 4
    return score


def row_value(row, key):
    try:
        return row[key]
    except Exception:
        return 0


def fetch_articles(limit=30):
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row

    columns = [r["name"] for r in conn.execute("PRAGMA table_info(articles)").fetchall()]
    today1 = datetime.now().strftime("%Y-%m-%d")
    today2 = datetime.now().strftime("%d-%m-%Y")

    date_cols = [
        c for c in columns
        if c.lower() in ["date", "published", "published_at", "published_date", "created_at", "saved_at", "timestamp", "run_date"]
    ]

    rows = []
    if date_cols:
        where = " OR ".join([f"{c} LIKE ?" for c in date_cols])
        try:
            rows = conn.execute(
                f"SELECT rowid AS _rowid, * FROM articles WHERE {where} ORDER BY rowid DESC LIMIT 700",
                [f"%{today1}%" for _ in date_cols],
            ).fetchall()
        except Exception:
            rows = []

        if not rows:
            try:
                rows = conn.execute(
                    f"SELECT rowid AS _rowid, * FROM articles WHERE {where} ORDER BY rowid DESC LIMIT 700",
                    [f"%{today2}%" for _ in date_cols],
                ).fetchall()
            except Exception:
                rows = []

    if not rows:
        rows = conn.execute("SELECT rowid AS _rowid, * FROM articles ORDER BY rowid DESC LIMIT 700").fetchall()

    conn.close()

    rows = sorted(rows, key=lambda r: (quality_score(r, columns), row_value(r, "_rowid")), reverse=True)

    selected = []
    seen = []
    duplicates = []
    incomplete = []

    for row in rows:
        title = pick(row, columns, ["title", "headline", "name"])
        if not clean(title):
            continue

        complete, reason = complete_sections(row, columns)
        if not complete:
            incomplete.append(f"{title} | Reason: {reason}")
            continue

        dup, reason = is_duplicate(row, columns, seen)
        if dup:
            duplicates.append(f"{title} | Reason: {reason}")
            continue

        selected.append(row)
        seen.append(seen_item(row, columns))

        if len(selected) >= limit:
            break

    log_path = Path(r"E:\Python project for bot\NewsExportImport\pdf_duplicate_removed_log.txt")
    with open(log_path, "w", encoding="utf-8") as f:
        f.write("PDF complete-news-only and duplicate removal log\n")
        f.write("Rule 1: Include only complete news with Summary, Trade Impact, SEZ Relevance and TAP Relevance.\n")
        f.write("Rule 2: Remove same URL, similar headline, similar content and same story family.\n")
        f.write("Rule 3: Do not force 30 items if clean complete unique news are fewer.\n\n")
        f.write(f"Selected complete unique news count: {len(selected)}\n\n")

        f.write("Duplicate / repetitive stories removed:\n")
        if duplicates:
            for item in duplicates:
                f.write("- " + item + "\n")
        else:
            f.write("No duplicate removed.\n")

        f.write("\nIncomplete / title-only news skipped:\n")
        if incomplete:
            for item in incomplete[:250]:
                f.write("- " + item + "\n")
        else:
            f.write("No incomplete news skipped.\n")

    return selected, columns


def add_header_footer(canvas, doc):
    width, height = A4
    canvas.saveState()

    canvas.setStrokeColor(NAVY)
    canvas.setLineWidth(2)
    canvas.rect(0.28 * inch, 0.28 * inch, width - 0.56 * inch, height - 0.56 * inch)

    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(0.7)
    canvas.rect(0.36 * inch, 0.36 * inch, width - 0.72 * inch, height - 0.72 * inch)

    canvas.setFillColor(NAVY)
    canvas.rect(0.28 * inch, height - 0.60 * inch, width - 0.56 * inch, 0.30 * inch, fill=1, stroke=0)

    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 7.5)
    canvas.drawCentredString(width / 2, height - 0.48 * inch, "MEPZ DAILY TRADE INTELLIGENCE")

    canvas.setFillColor(colors.grey)
    canvas.setFont("Helvetica", 6.5)
    canvas.drawCentredString(width / 2, 0.18 * inch, "Generated by MEPZ Trade Intelligence News Bot")

    canvas.restoreState()


def style(name, font, size, leading, color, **kwargs):
    return ParagraphStyle(
        name,
        fontName=font,
        fontSize=size,
        leading=leading,
        textColor=color,
        wordWrap="CJK",
        splitLongWords=1,
        **kwargs,
    )


def create_pdf(slot="evening"):
    rows, columns = fetch_articles(limit=30)

    today = datetime.now().strftime("%Y-%m-%d")
    display_date = datetime.now().strftime("%d %B %Y")
    pdf_path = OUTPUT_DIR / f"Trade_News_{today}.pdf"

    title_style = style("Title", "Helvetica-Bold", 20, 24, NAVY, alignment=1, spaceAfter=8)
    center_style = style("Center", "Helvetica", 10, 13, colors.black, alignment=1, spaceAfter=8)
    note_style = style("Note", "Helvetica", 9, 12, colors.black, borderColor=GOLD, borderWidth=0.7, borderPadding=7, backColor=colors.white, spaceAfter=10)
    category_style = style("Category", "Helvetica-Bold", 14, 18, colors.white, backColor=NAVY, borderPadding=7, spaceBefore=8, spaceAfter=8)
    news_title_style = style("NewsTitle", "Helvetica-Bold", 10.2, 13, NAVY, spaceAfter=5)
    meta_style = style("Meta", "Helvetica", 8.5, 10.5, colors.black, spaceAfter=4)
    hashtags_style = style("Hashtags", "Helvetica-Bold", 8.5, 10.5, colors.black, spaceAfter=5)
    subhead_style = style("Subhead", "Helvetica-Bold", 9.5, 12, NAVY, spaceBefore=4, spaceAfter=3)
    body_style = style("Body", "Helvetica", 9, 12, colors.black, spaceAfter=5)
    link_style = style("Link", "Helvetica-Bold", 8.5, 10.5, LINK_BLUE, spaceAfter=10)

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.45 * inch,
    )

    story = []

    story.append(Paragraph("Daily Trade Intelligence News", title_style))
    story.append(Paragraph(f"News Date: {safe(display_date)}", center_style))
    story.append(Paragraph(
        safe(f"End-of-day compilation of news already shared through the Trade Intelligence Bot. Total news items: {len(rows)}."),
        note_style,
    ))


    # Category Count table
    cat_counts = {}
    cat_order = []

    for row in rows:
        cat_name = raw_category_for_count(row, columns)
        if not cat_name:
            cat_name = "Uncategorised"

        if cat_name not in cat_counts:
            cat_counts[cat_name] = 0
            cat_order.append(cat_name)

        cat_counts[cat_name] += 1

    if cat_counts:
        story.append(Paragraph("Category Count", subhead_style))

        cat_count_data = [["Category", "Count"]]

        for cat_name in cat_order:
            cat_count_data.append([
                Paragraph(safe(cat_name), body_style),
                str(cat_counts[cat_name]),
            ])

        cat_table = Table(
            cat_count_data,
            colWidths=[4.55 * inch, 0.75 * inch],
            hAlign="LEFT",
            repeatRows=1,
        )

        cat_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("ALIGN", (1, 0), (1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.lightgrey),
            ("BACKGROUND", (0, 1), (-1, -1), colors.white),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))

        story.append(cat_table)
        story.append(Spacer(1, 12))

    grouped = {}
    for row in rows:
        category = normalize_category(pick(row, columns, ["category", "news_category", "desk", "section"]))
        grouped.setdefault(category, []).append(row)

    ordered = [c for c in CATEGORY_ORDER if c in grouped] + [c for c in grouped if c not in CATEGORY_ORDER]

    for category in ordered:
        story.append(Paragraph(safe(category), category_style))

        for i, row in enumerate(grouped[category], start=1):
            title = pick(row, columns, ["title", "headline", "name"]) or "Untitled News"
            source = pick(row, columns, ["source", "publisher", "source_name"]) or "Not specified"
            title = strip_source_suffix(title, source)
            published = pick(row, columns, ["published", "published_at", "published_date", "date", "created_at", "saved_at"])
            hashtags = pick(row, columns, ["hashtags", "tags"]) or "#MEPZ #TradeIntelligence"
            summary = best_summary(row, columns, title)
            trade = pick(row, columns, ["trade_impact", "impact"])
            sez = pick(row, columns, ["sez_relevance", "industrial_relevance"])
            tap = pick(row, columns, ["tap_relevance", "region_relevance"])
            url = pick(row, columns, ["url", "link", "source_url"])

            block = []
            block.append(Paragraph(safe(f"{i}. {title}"), news_title_style))
            block.append(Paragraph(safe(f"Source: {source}"), meta_style))

            if published:
                block.append(Paragraph(safe(f"Published: {published}"), meta_style))

            block.append(Paragraph(safe(f"Tags: {hashtags}"), hashtags_style))

            block.append(Paragraph(safe(short_text(summary, 520)), body_style))

            block.append(Paragraph("Trade / Economic Impact", subhead_style))
            block.append(Paragraph(safe(short_text(trade, 300)), body_style))

            block.append(Paragraph("SEZ / Industrial Relevance", subhead_style))
            block.append(Paragraph(safe(short_text(sez, 300)), body_style))

            block.append(Paragraph("TAP Region/Relevance", subhead_style))
            block.append(Paragraph(safe(short_text(tap, 300)), body_style))

            if url:
                safe_url = clean(url).replace("&", "&amp;").replace("<", "").replace(">", "")
                block.append(Paragraph(f'<link href="{safe_url}">Source Link: Click here to open source</link>', link_style))
            else:
                block.append(Paragraph("Source Link: Not available", link_style))

            block.append(Spacer(1, 8))
            story.append(KeepTogether(block))

    doc.build(story, onFirstPage=add_header_footer, onLaterPages=add_header_footer)

    print("PDF created successfully:")
    print(pdf_path)
    return pdf_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--slot", default="evening")
    args = parser.parse_args()
    create_pdf(slot=args.slot)


if __name__ == "__main__":
    main()



