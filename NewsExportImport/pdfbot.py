# # -*- coding: utf-8 -*-

# import argparse
# import html
# import os
# import re
# from datetime import datetime, timedelta
# from pathlib import Path

# from reportlab.lib import colors
# from reportlab.lib.enums import TA_CENTER
# from reportlab.lib.pagesizes import A4
# from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
# from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether
# from reportlab.pdfgen.canvas import Canvas


# NEWSBOT_OUTPUT_DIR = r"E:\Python project for bot\NewsExportImport\NewsBotOutput"
# PDF_OUTPUT_DIR = r"E:\Python project for bot\NewsExportImport\PDFs"


# CATEGORY_ORDER = [
#     "TRADE UPDATES",
#     "LOGISTICS & INDUSTRIAL",
#     "MANUFACTURING & INDUSTRY",
#     "POLICY & COMPLIANCE",
#     "ECONOMY & FINANCE",
#     "SEZ UPDATES",
#     "GLOBAL & EMERGING TRADE",
# ]


# def clean_for_pdf(text):
#     text = text.replace("**", "")
#     text = re.sub(r"[\U00010000-\U0010ffff]", "", text)
#     return html.escape(text.strip())


# def clean_category(text):
#     text = text.replace("**", "")
#     text = re.sub(r"[\U00010000-\U0010ffff]", "", text)
#     return text.strip().upper()


# def get_target_date(args):
#     if args.date:
#         return args.date

#     if args.yesterday:
#         return (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

#     return datetime.now().strftime("%Y-%m-%d")


# def find_txt_files(target_date):
#     folder = Path(NEWSBOT_OUTPUT_DIR)
#     return sorted(folder.glob(f"trade_update_{target_date}_*.txt"))


# def read_exact_news(files):
#     parts = []

#     for file in files:
#         text = file.read_text(encoding="utf-8", errors="ignore").strip()
#         if text:
#             parts.append(text)

#     return "\n\n\n".join(parts)


# def detect_category(line):
#     clean = clean_category(line)

#     for category in CATEGORY_ORDER:
#         if category in clean:
#             return category

#     return None


# def extract_links(line):
#     return re.findall(r"https?://[^\s<>)]+", line)


# def make_clickable_source_link(url):
#     clean_url = url.rstrip(".,)")
#     escaped_url = html.escape(clean_url, quote=True)
#     return f'<a href="{escaped_url}">Click here to open source</a>'


# def remove_old_numbering(text):
#     text = text.replace("**", "").strip()

#     while re.match(r"^\d+\.\s+", text):
#         text = re.sub(r"^\d+\.\s+", "", text).strip()

#     return text


# def is_meta_line(line):
#     clean = line.replace("**", "").strip()
#     return clean.startswith(("Source:", "Published:", "ðŸ—žï¸ Source:", "ðŸ•’ Published:"))


# def is_section_heading(line):
#     clean = line.replace("**", "").strip()
#     return (
#         "Trade / Economic Impact" in clean
#         or "SEZ / Industrial Relevance" in clean
#         or "TAP Region/Relevance" in clean
#     )


# def is_noise_line(line):
#     clean = line.replace("**", "").strip()

#     if not clean:
#         return True

#     if clean.startswith(("â”â”â”â”â”â”â”â”", "â”€â”€â”€â”€â”€â”€")):
#         return True

#     if "Trade Intelligence Update" in clean:
#         return True

#     if "Good Morning" in clean or "Good Afternoon" in clean or "Good Evening" in clean or "Good Night" in clean:
#         return True

#     if "Full Data:" in clean:
#         return True

#     return False


# def is_news_title(line):
#     clean = line.replace("**", "").strip()

#     if not clean:
#         return False

#     if detect_category(clean):
#         return False

#     if is_noise_line(clean):
#         return False

#     if is_meta_line(clean):
#         return False

#     if is_section_heading(clean):
#         return False

#     if clean.startswith(("ðŸš€", "ðŸ“Š", "ðŸ­", "ðŸŒ", "ðŸ·ï¸", "ðŸ”—", "ðŸ—žï¸", "ðŸ•’", "â€¢")):
#         return False

#     if extract_links(clean):
#         return False

#     if re.match(r"^\*?\*?\d+\.\s+.+", clean):
#         return True

#     return False


# def is_insight_heading(line):
#     clean = line.replace("**", "").strip()

#     if not clean:
#         return False

#     if is_meta_line(clean):
#         return False

#     if is_section_heading(clean):
#         return False

#     if extract_links(clean):
#         return False

#     if clean.startswith(("â€¢", "ðŸ”—", "ðŸ—žï¸", "ðŸ•’", "ðŸ·ï¸")):
#         return False

#     return len(clean) <= 85


# def group_news_by_heading(content):
#     grouped = {category: [] for category in CATEGORY_ORDER}

#     current_category = "GLOBAL & EMERGING TRADE"
#     current_news = []
#     seen_blocks = set()

#     def save_current_news():
#         nonlocal current_news

#         if not current_news:
#             return

#         block = "\n".join(current_news).strip()
#         key = re.sub(r"\s+", " ", block.lower())[:300]

#         if block and key not in seen_blocks:
#             grouped[current_category].append(block)
#             seen_blocks.add(key)

#         current_news = []

#     for raw_line in content.splitlines():
#         line = raw_line.strip()

#         category = detect_category(line)

#         if category:
#             save_current_news()
#             current_category = category
#             continue

#         if is_noise_line(line):
#             continue

#         if is_news_title(line):
#             save_current_news()
#             current_news.append(line)
#             continue

#         if current_news:
#             current_news.append(line)

#     save_current_news()

#     return {category: items for category, items in grouped.items() if items}


# def draw_page_border(canvas: Canvas, doc):
#     width, height = A4

#     canvas.saveState()

#     canvas.setFillColor(colors.HexColor("#F7FAFD"))
#     canvas.rect(0, 0, width, height, fill=1, stroke=0)

#     canvas.setStrokeColor(colors.HexColor("#12355B"))
#     canvas.setLineWidth(2)
#     canvas.rect(18, 18, width - 36, height - 36)

#     canvas.setStrokeColor(colors.HexColor("#D9A441"))
#     canvas.setLineWidth(1)
#     canvas.rect(25, 25, width - 50, height - 50)

#     canvas.setFillColor(colors.HexColor("#12355B"))
#     canvas.rect(18, height - 42, width - 36, 24, fill=1, stroke=0)

#     canvas.setFont("Helvetica-Bold", 8)
#     canvas.setFillColor(colors.white)
#     canvas.drawCentredString(width / 2, height - 34, "MEPZ DAILY TRADE INTELLIGENCE")

#     canvas.setFont("Helvetica", 8)
#     canvas.setFillColor(colors.HexColor("#666666"))
#     canvas.drawCentredString(width / 2, 12, "Generated by MEPZ Trade Intelligence News Bot")

#     canvas.restoreState()


# def make_pdf(content, target_date):
#     os.makedirs(PDF_OUTPUT_DIR, exist_ok=True)

#     pdf_path = Path(PDF_OUTPUT_DIR) / f"Trade_News_{target_date}.pdf"

#     grouped_news = group_news_by_heading(content)

#     styles = getSampleStyleSheet()

#     title_style = ParagraphStyle(
#         "TitleStyle",
#         parent=styles["Title"],
#         fontName="Helvetica-Bold",
#         fontSize=22,
#         leading=26,
#         textColor=colors.HexColor("#12355B"),
#         alignment=TA_CENTER,
#         spaceAfter=8,
#     )

#     date_style = ParagraphStyle(
#         "DateStyle",
#         parent=styles["Normal"],
#         fontName="Helvetica",
#         fontSize=11,
#         leading=14,
#         textColor=colors.HexColor("#111111"),
#         alignment=TA_CENTER,
#         spaceAfter=14,
#     )

#     summary_style = ParagraphStyle(
#         "SummaryStyle",
#         parent=styles["Normal"],
#         fontName="Helvetica",
#         fontSize=10.5,
#         leading=15,
#         textColor=colors.HexColor("#111111"),
#         backColor=colors.HexColor("#EEF4FA"),
#         borderColor=colors.HexColor("#D9A441"),
#         borderWidth=0.8,
#         borderPadding=8,
#         spaceAfter=14,
#         wordWrap="CJK",
#         splitLongWords=True,
#     )

#     category_style = ParagraphStyle(
#         "CategoryStyle",
#         parent=styles["Normal"],
#         fontName="Helvetica-Bold",
#         fontSize=15,
#         leading=18,
#         textColor=colors.white,
#         backColor=colors.HexColor("#12355B"),
#         borderPadding=8,
#         spaceBefore=13,
#         spaceAfter=11,
#         wordWrap="CJK",
#         splitLongWords=True,
#     )

#     body_style = ParagraphStyle(
#         "BodyStyle",
#         parent=styles["Normal"],
#         fontName="Helvetica",
#         fontSize=10.5,
#         leading=15.2,
#         textColor=colors.HexColor("#111111"),
#         spaceAfter=6,
#         wordWrap="CJK",
#         splitLongWords=True,
#         allowWidows=0,
#         allowOrphans=0,
#     )

#     news_title_style = ParagraphStyle(
#         "NewsTitleStyle",
#         parent=styles["Normal"],
#         fontName="Helvetica-Bold",
#         fontSize=11.5,
#         leading=15.8,
#         textColor=colors.HexColor("#12355B"),
#         spaceBefore=9,
#         spaceAfter=6,
#         wordWrap="CJK",
#         splitLongWords=True,
#         allowWidows=0,
#         allowOrphans=0,
#     )

#     insight_heading_style = ParagraphStyle(
#         "InsightHeadingStyle",
#         parent=styles["Normal"],
#         fontName="Helvetica-Bold",
#         fontSize=10.8,
#         leading=14.8,
#         textColor=colors.HexColor("#12355B"),
#         spaceBefore=5,
#         spaceAfter=4,
#         wordWrap="CJK",
#         splitLongWords=True,
#     )

#     section_heading_style = ParagraphStyle(
#         "SectionHeadingStyle",
#         parent=styles["Normal"],
#         fontName="Helvetica-Bold",
#         fontSize=10.8,
#         leading=14.8,
#         textColor=colors.HexColor("#111111"),
#         spaceBefore=7,
#         spaceAfter=4,
#         wordWrap="CJK",
#         splitLongWords=True,
#     )

#     link_style = ParagraphStyle(
#         "LinkStyle",
#         parent=styles["Normal"],
#         fontName="Helvetica-Bold",
#         fontSize=10,
#         leading=13.5,
#         textColor=colors.HexColor("#0056B3"),
#         spaceAfter=7,
#         wordWrap="CJK",
#         splitLongWords=True,
#     )

#     doc = SimpleDocTemplate(
#         str(pdf_path),
#         pagesize=A4,
#         leftMargin=42,
#         rightMargin=42,
#         topMargin=52,
#         bottomMargin=38,
#     )

#     story = []

#     display_date = datetime.strptime(target_date, "%Y-%m-%d").strftime("%d %B %Y")
#     total_news = sum(len(items) for items in grouped_news.values())

#     story.append(Paragraph("Daily Trade Intelligence News", title_style))
#     story.append(Paragraph(f"News Date: {display_date}", date_style))
#     story.append(
#         Paragraph(
#             f"End-of-day compilation of news already shared through the Trade Intelligence Bot. Total news items: {total_news}.",
#             summary_style,
#         )
#     )

#     for category in CATEGORY_ORDER:
#         news_blocks = grouped_news.get(category, [])

#         if not news_blocks:
#             continue

#         story.append(Paragraph(category, category_style))

#         for index, block in enumerate(news_blocks, start=1):
#             lines = block.splitlines()
#             first_written = False
#             insight_heading_done = False
#             one_news_story = []

#             for line in lines:
#                 line = line.strip()

#                 if not line:
#                     one_news_story.append(Spacer(1, 4))
#                     continue

#                 if is_noise_line(line):
#                     continue

#                 links = extract_links(line)

#                 if not first_written:
#                     title_line = remove_old_numbering(line)

#                     one_news_story.append(
#                         Paragraph(
#                             f"{index}. {clean_for_pdf(title_line)}",
#                             news_title_style,
#                         )
#                     )

#                     first_written = True
#                     continue

#                 if is_meta_line(line):
#                     one_news_story.append(Paragraph(clean_for_pdf(line), body_style))
#                     continue

#                 if is_section_heading(line):
#                     one_news_story.append(Paragraph(clean_for_pdf(line), section_heading_style))
#                     continue

#                 if links:
#                     for url in links:
#                         one_news_story.append(
#                             Paragraph(
#                                 f"Source Link: {make_clickable_source_link(url)}",
#                                 link_style,
#                             )
#                         )
#                     continue

#                 if not insight_heading_done and is_insight_heading(line):
#                     one_news_story.append(Paragraph(clean_for_pdf(line), insight_heading_style))
#                     insight_heading_done = True
#                     continue

#                 one_news_story.append(Paragraph(clean_for_pdf(line), body_style))

#             one_news_story.append(Spacer(1, 12))
#             story.append(KeepTogether(one_news_story))

#     doc.build(story, onFirstPage=draw_page_border, onLaterPages=draw_page_border)

#     return pdf_path


# def main():
#     parser = argparse.ArgumentParser()
#     parser.add_argument("--date", help="Date in YYYY-MM-DD format")
#     parser.add_argument("--yesterday", action="store_true", help="Generate PDF for yesterday")
#     args = parser.parse_args()

#     target_date = get_target_date(args)

#     print("Target date:", target_date)

#     files = find_txt_files(target_date)

#     if not files:
#         print("No news text files found for this date.")
#         print("Checked:", NEWSBOT_OUTPUT_DIR)
#         return

#     print("Files found:")
#     for file in files:
#         print(" -", file.name)

#     content = read_exact_news(files)

#     if not content:
#         print("Files found, but no content inside.")
#         return

#     pdf_path = make_pdf(content, target_date)

#     print("PDF created successfully:")
#     print(pdf_path)

#     try:
#         os.startfile(PDF_OUTPUT_DIR)
#     except Exception:
#         pass


# if __name__ == "__main__":
#     main()


# new code updated

# -*- coding: utf-8 -*-
# -*- coding: utf-8 -*-

# updated on 23-06-2026

import argparse
import html
import os
import re
from datetime import datetime, timedelta
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether
from reportlab.pdfgen.canvas import Canvas


NEWSBOT_OUTPUT_DIR = r"E:\Python project for bot\NewsExportImport\NewsBotOutput"
PDF_OUTPUT_DIR = r"E:\Python project for bot\NewsExportImport\PDFs"


CATEGORY_ORDER = [
    "TRADE UPDATES",
    "LOGISTICS & INDUSTRIAL",
    "MANUFACTURING & INDUSTRY",
    "POLICY & COMPLIANCE",
    "ECONOMY & FINANCE",
    "SEZ UPDATES",
    "GLOBAL & EMERGING TRADE",
]


CATEGORY_DISPLAY = {
    "TRADE UPDATES": "TRADE UPDATES",
    "LOGISTICS & INDUSTRIAL": "LOGISTICS & INDUSTRIAL",
    "MANUFACTURING & INDUSTRY": "MANUFACTURING & INDUSTRY",
    "POLICY & COMPLIANCE": "POLICY & COMPLIANCE",
    "ECONOMY & FINANCE": "ECONOMY & FINANCE",
    "SEZ UPDATES": "SEZ UPDATES",
    "GLOBAL & EMERGING TRADE": "GLOBAL & EMERGING TRADE",
}


def clean_for_pdf(text):
    text = text.replace("**", "")
    text = re.sub(r"[\U00010000-\U0010ffff]", "", text)
    return html.escape(text.strip())


def clean_category(text):
    text = text.replace("**", "")
    text = re.sub(r"[\U00010000-\U0010ffff]", "", text)
    return text.strip().upper()


def get_target_date(args):
    if args.date:
        return args.date

    if args.yesterday:
        return (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    return datetime.now().strftime("%Y-%m-%d")


def find_txt_files(target_date):
    folder = Path(NEWSBOT_OUTPUT_DIR)
    return sorted(folder.glob(f"trade_update_{target_date}_*.txt"))


def read_exact_news(files):
    parts = []

    for file in files:
        text = file.read_text(encoding="utf-8", errors="ignore").strip()
        if text:
            parts.append(text)

    return "\n\n\n".join(parts)


def detect_category(line):
    clean = clean_category(line)

    for category in CATEGORY_ORDER:
        if category in clean:
            return category

    return None


def extract_links(line):
    return re.findall(r"https?://[^\s<>)]+", line)


def make_clickable_source_link(url):
    clean_url = url.rstrip(".,)")
    escaped_url = html.escape(clean_url, quote=True)
    return f'<a href="{escaped_url}">Click here to open source</a>'


def remove_old_numbering(text):
    text = text.replace("**", "").strip()

    while re.match(r"^\d+\.\s+", text):
        text = re.sub(r"^\d+\.\s+", "", text).strip()

    return text


def is_meta_line(line):
    clean = line.replace("**", "").strip()
    return clean.startswith(("Source:", "Published:", "ðŸ—žï¸ Source:", "ðŸ•’ Published:"))


def is_hashtag_line(line):
    clean = line.replace("**", "").strip()
    return clean.startswith(("ðŸ·ï¸", "#")) or ("#" in clean and len(clean) <= 220)


def is_section_heading(line):
    clean = line.replace("**", "").strip()
    return (
        "Trade / Economic Impact" in clean
        or "SEZ / Industrial Relevance" in clean
        or "TAP Region/Relevance" in clean
    )


def is_noise_line(line):
    clean = line.replace("**", "").strip()

    if not clean:
        return True

    if clean.startswith(("â”â”â”â”â”â”â”â”", "â”€â”€â”€â”€â”€â”€")):
        return True

    if "Trade Intelligence Update" in clean:
        return True

    if "Good Morning" in clean or "Good Afternoon" in clean or "Good Evening" in clean or "Good Night" in clean:
        return True

    if "Full Data:" in clean:
        return True

    return False


def is_news_title(line):
    clean = line.replace("**", "").strip()

    if not clean:
        return False

    if detect_category(clean):
        return False

    if is_noise_line(clean):
        return False

    if is_meta_line(clean):
        return False

    if is_section_heading(clean):
        return False

    if is_hashtag_line(clean):
        return False

    if clean.startswith(("ðŸš€", "ðŸ“Š", "ðŸ­", "ðŸŒ", "ðŸ·ï¸", "ðŸ”—", "ðŸ—žï¸", "ðŸ•’", "â€¢")):
        return False

    if extract_links(clean):
        return False

    if re.match(r"^\*?\*?\d+\.\s+.+", clean):
        return True

    return False


def is_insight_heading(line):
    clean = line.replace("**", "").strip()

    if not clean:
        return False

    if is_meta_line(clean):
        return False

    if is_section_heading(clean):
        return False

    if is_hashtag_line(clean):
        return False

    if extract_links(clean):
        return False

    if clean.startswith(("â€¢", "ðŸ”—", "ðŸ—žï¸", "ðŸ•’", "ðŸ·ï¸")):
        return False

    return len(clean) <= 85


def group_news_by_heading(content):
    grouped = {category: [] for category in CATEGORY_ORDER}

    current_category = "GLOBAL & EMERGING TRADE"
    current_news = []
    seen_blocks = set()

    def save_current_news():
        nonlocal current_news

        if not current_news:
            return

        block = "\n".join(current_news).strip()
        key = re.sub(r"\s+", " ", block.lower())[:300]

        if block and key not in seen_blocks:
            grouped[current_category].append(block)
            seen_blocks.add(key)

        current_news = []

    for raw_line in content.splitlines():
        line = raw_line.strip()

        category = detect_category(line)

        if category:
            save_current_news()
            current_category = category
            continue

        if is_noise_line(line):
            continue

        if is_news_title(line):
            save_current_news()
            current_news.append(line)
            continue

        if current_news:
            current_news.append(line)

    save_current_news()

    return {category: items for category, items in grouped.items() if items}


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

    canvas.setFont("Helvetica-Bold", 8)
    canvas.setFillColor(colors.white)
    canvas.drawCentredString(width / 2, height - 34, "MEPZ DAILY TRADE INTELLIGENCE")

    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawCentredString(width / 2, 12, "Generated by MEPZ Trade Intelligence News Bot")

    canvas.restoreState()


def make_pdf(content, target_date):
    os.makedirs(PDF_OUTPUT_DIR, exist_ok=True)

    pdf_path = Path(PDF_OUTPUT_DIR) / f"Trade_News_{target_date}.pdf"
    grouped_news = group_news_by_heading(content)

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "TitleStyle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=22,
        leading=26,
        textColor=colors.HexColor("#12355B"),
        alignment=TA_CENTER,
        spaceAfter=8,
        wordWrap="CJK",
        splitLongWords=True,
    )

    date_style = ParagraphStyle(
        "DateStyle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#111111"),
        alignment=TA_CENTER,
        spaceAfter=14,
        wordWrap="CJK",
        splitLongWords=True,
    )

    summary_style = ParagraphStyle(
        "SummaryStyle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=15,
        textColor=colors.HexColor("#111111"),
        backColor=colors.HexColor("#EEF4FA"),
        borderColor=colors.HexColor("#D9A441"),
        borderWidth=0.8,
        borderPadding=8,
        spaceAfter=14,
        wordWrap="CJK",
        splitLongWords=True,
    )

    category_style = ParagraphStyle(
        "CategoryStyle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=18,
        textColor=colors.white,
        backColor=colors.HexColor("#12355B"),
        borderPadding=8,
        spaceBefore=13,
        spaceAfter=11,
        wordWrap="CJK",
        splitLongWords=True,
        allowWidows=0,
        allowOrphans=0,
    )

    body_style = ParagraphStyle(
        "BodyStyle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=15.2,
        textColor=colors.HexColor("#111111"),
        spaceAfter=6,
        wordWrap="CJK",
        splitLongWords=True,
        allowWidows=0,
        allowOrphans=0,
    )

    hashtag_style = ParagraphStyle(
        "HashtagStyle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=15.2,
        textColor=colors.HexColor("#111111"),
        spaceAfter=6,
        wordWrap="CJK",
        splitLongWords=True,
    )

    news_title_style = ParagraphStyle(
        "NewsTitleStyle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11.5,
        leading=15.8,
        textColor=colors.HexColor("#12355B"),
        spaceBefore=9,
        spaceAfter=6,
        wordWrap="CJK",
        splitLongWords=True,
        allowWidows=0,
        allowOrphans=0,
    )

    insight_heading_style = ParagraphStyle(
        "InsightHeadingStyle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10.8,
        leading=14.8,
        textColor=colors.HexColor("#12355B"),
        spaceBefore=5,
        spaceAfter=4,
        wordWrap="CJK",
        splitLongWords=True,
    )

    section_heading_style = ParagraphStyle(
        "SectionHeadingStyle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10.8,
        leading=14.8,
        textColor=colors.HexColor("#111111"),
        spaceBefore=7,
        spaceAfter=4,
        wordWrap="CJK",
        splitLongWords=True,
    )

    link_style = ParagraphStyle(
        "LinkStyle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=13.5,
        textColor=colors.HexColor("#0056B3"),
        spaceAfter=7,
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

    display_date = datetime.strptime(target_date, "%Y-%m-%d").strftime("%d %B %Y")
    total_news = sum(len(items) for items in grouped_news.values())

    story.append(Paragraph("Daily Trade Intelligence News", title_style))
    story.append(Paragraph(f"News Date: {display_date}", date_style))
    story.append(
        Paragraph(
            f"End-of-day compilation of news already shared through the Trade Intelligence Bot. Total news items: {total_news}.",
            summary_style,
        )
    )

    for category in CATEGORY_ORDER:
        news_blocks = grouped_news.get(category, [])

        if not news_blocks:
            continue

        display_category = CATEGORY_DISPLAY.get(category, category)
        first_category_block = True

        for index, block in enumerate(news_blocks, start=1):
            lines = block.splitlines()
            first_written = False
            insight_heading_done = False
            one_news_story = []

            for line in lines:
                line = line.strip()

                if not line:
                    one_news_story.append(Spacer(1, 4))
                    continue

                if is_noise_line(line):
                    continue

                links = extract_links(line)

                if not first_written:
                    title_line = remove_old_numbering(line)
                    one_news_story.append(
                        Paragraph(
                            f"{index}. {clean_for_pdf(title_line)}",
                            news_title_style,
                        )
                    )
                    first_written = True
                    continue

                if is_meta_line(line):
                    one_news_story.append(Paragraph(clean_for_pdf(line), body_style))
                    continue

                if is_hashtag_line(line):
                    one_news_story.append(Paragraph(clean_for_pdf(line), hashtag_style))
                    continue

                if is_section_heading(line):
                    one_news_story.append(Paragraph(clean_for_pdf(line), section_heading_style))
                    continue

                if links:
                    for url in links:
                        one_news_story.append(
                            Paragraph(
                                f"Source Link: {make_clickable_source_link(url)}",
                                link_style,
                            )
                        )
                    continue

                if not insight_heading_done and is_insight_heading(line):
                    one_news_story.append(Paragraph(clean_for_pdf(line), insight_heading_style))
                    insight_heading_done = True
                    continue

                one_news_story.append(Paragraph(clean_for_pdf(line), body_style))

            one_news_story.append(Spacer(1, 12))

            if first_category_block:
                category_and_first_news = [
                    Paragraph(clean_for_pdf(display_category), category_style)
                ]
                category_and_first_news.extend(one_news_story)
                story.append(KeepTogether(category_and_first_news))
                first_category_block = False
            else:
                story.append(KeepTogether(one_news_story))

    doc.build(story, onFirstPage=draw_page_border, onLaterPages=draw_page_border)

    return pdf_path

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", help="Date in YYYY-MM-DD format")
    parser.add_argument("--yesterday", action="store_true", help="Generate PDF for yesterday")
    args = parser.parse_args()

    target_date = get_target_date(args)

    print("Target date:", target_date)

    files = find_txt_files(target_date)

    if not files:
        print("No news text files found for this date.")
        print("Checked:", NEWSBOT_OUTPUT_DIR)
        return

    print("Files found:")
    for file in files:
        print(" -", file.name)

    content = read_exact_news(files)

    if not content:
        print("Files found, but no content inside.")
        return

    pdf_path = make_pdf(content, target_date)

    print("PDF created successfully:")
    print(pdf_path)

    try:
        os.startfile(PDF_OUTPUT_DIR)
    except Exception:
        pass


if __name__ == "__main__":
    main()








