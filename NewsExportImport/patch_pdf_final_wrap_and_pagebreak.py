from pathlib import Path
import re

path = Path(r"E:\Python project for bot\NewsExportImport\generate_local_pdf_from_db.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_final_wrap_pagebreak.py")
backup.write_text(text, encoding="utf-8")

# Add KeepTogether import
text = text.replace(
    "from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle",
    "from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether"
)

# Add safe PDF text helper after clean()
helper = r'''

def safe_pdf_text(value):
    value = clean(value)

    # Remove symbols that render wrongly in ReportLab default fonts
    value = value.replace("â– ", "")
    value = value.replace("Ã¢â€“", "")
    value = value.replace("Ã¢â‚¬â€", "-")
    value = value.replace("Ã¢â‚¬â€œ", "-")
    value = value.replace("â€“", "-")
    value = value.replace("â€”", "-")
    value = value.replace("â€œ", '"')
    value = value.replace("â€", '"')
    value = value.replace("â€˜", "'")
    value = value.replace("â€™", "'")

    # Escape XML-sensitive characters for Paragraph
    value = value.replace("&", "&amp;")
    value = value.replace("<", "&lt;")
    value = value.replace(">", "&gt;")

    return value


def p(text_value, style):
    return Paragraph(safe_pdf_text(text_value), style)
'''

if "def safe_pdf_text(" not in text:
    marker = "def short_text("
    if marker not in text:
        raise SystemExit("Could not find def short_text marker.")
    text = text.replace(marker, helper + "\n\n" + marker, 1)

# Add wordWrap safely inside ParagraphStyle blocks only if not already present
style_names = [
    "title_style",
    "center_style",
    "note_style",
    "category_style",
    "news_title_style",
    "meta_style",
    "hashtags_style",
    "subhead_style",
    "body_style",
    "link_style",
]

for name in style_names:
    pattern = rf"({name}\s*=\s*ParagraphStyle\([\s\S]*?\n\s*\))"
    match = re.search(pattern, text)
    if not match:
        continue

    block = match.group(1)

    if "wordWrap" in block:
        continue

    new_block = block[:-1].rstrip()
    if new_block.endswith(","):
        new_block += '\n        wordWrap="CJK",\n        splitLongWords=1,\n    )'
    else:
        new_block += ',\n        wordWrap="CJK",\n        splitLongWords=1,\n    )'

    text = text.replace(block, new_block, 1)

# Replace broken bullet output lines
text = text.replace(
    'story.append(Paragraph(f"â–  Source: {source}", meta_style))',
    'block.append(p(f"Source: {source}", meta_style))'
)

text = text.replace(
    'story.append(Paragraph(f"â–  {hashtags}", hashtags_style))',
    'block.append(p(f"Tags: {hashtags}", hashtags_style))'
)

# Replace simple story.append paragraphs inside news loop with block-based KeepTogether
old_loop_start = '''        for i, row in enumerate(grouped[category], start=1):
            title = pick(row, columns, ["title", "headline", "name"]) or "Untitled News"
            source = pick(row, columns, ["source", "publisher", "source_name"]) or "Not specified"
            published = pick(row, columns, ["published", "published_at", "published_date", "date", "created_at", "saved_at"])
            hashtags = pick(row, columns, ["hashtags", "tags"]) or "#MEPZ #TradeIntelligence"
            summary = best_summary_for_pdf(row, columns, title)
            trade_impact = pick(row, columns, ["trade_impact", "impact"])
            sez_relevance = pick(row, columns, ["sez_relevance", "industrial_relevance"])
            tap_relevance = pick(row, columns, ["tap_relevance", "region_relevance"])
            url = pick(row, columns, ["url", "link", "source_url"])

            story.append(Paragraph(f"{i}. {clean(title)}", news_title_style))
            story.append(Paragraph(f"â–  Source: {source}", meta_style))

            if published:
                story.append(Paragraph(f"Published: {published}", meta_style))

            story.append(Paragraph(f"â–  {hashtags}", hashtags_style))

            if summary:
                story.append(Paragraph(short_text(summary, 260), body_style))

            if trade_impact:
                story.append(Paragraph("Trade / Economic Impact", subhead_style))
                story.append(Paragraph(short_text(trade_impact, 260), body_style))

            if sez_relevance:
                story.append(Paragraph("SEZ / Industrial Relevance", subhead_style))
                story.append(Paragraph(short_text(sez_relevance, 260), body_style))

            if tap_relevance:
                story.append(Paragraph("TAP Region/Relevance", subhead_style))
                story.append(Paragraph(short_text(tap_relevance, 260), body_style))

            if url:
                story.append(Paragraph(f'<link href="{url}">Source Link: Click here to open source</link>', link_style))
            else:
                story.append(Paragraph("Source Link: Not available", link_style))

            story.append(Spacer(1, 8))
'''

new_loop_start = '''        for i, row in enumerate(grouped[category], start=1):
            title = pick(row, columns, ["title", "headline", "name"]) or "Untitled News"
            source = pick(row, columns, ["source", "publisher", "source_name"]) or "Not specified"
            published = pick(row, columns, ["published", "published_at", "published_date", "date", "created_at", "saved_at"])
            hashtags = pick(row, columns, ["hashtags", "tags"]) or "#MEPZ #TradeIntelligence"
            summary = best_summary_for_pdf(row, columns, title)
            trade_impact = pick(row, columns, ["trade_impact", "impact"])
            sez_relevance = pick(row, columns, ["sez_relevance", "industrial_relevance"])
            tap_relevance = pick(row, columns, ["tap_relevance", "region_relevance"])
            url = pick(row, columns, ["url", "link", "source_url"])

            block = []

            block.append(p(f"{i}. {clean(title)}", news_title_style))
            block.append(p(f"Source: {source}", meta_style))

            if published:
                block.append(p(f"Published: {published}", meta_style))

            block.append(p(f"Tags: {hashtags}", hashtags_style))

            if summary:
                block.append(p(short_text(summary, 260), body_style))

            if trade_impact:
                block.append(p("Trade / Economic Impact", subhead_style))
                block.append(p(short_text(trade_impact, 260), body_style))

            if sez_relevance:
                block.append(p("SEZ / Industrial Relevance", subhead_style))
                block.append(p(short_text(sez_relevance, 260), body_style))

            if tap_relevance:
                block.append(p("TAP Region/Relevance", subhead_style))
                block.append(p(short_text(tap_relevance, 260), body_style))

            if url:
                safe_url = clean(url).replace("&", "&amp;").replace("<", "").replace(">", "")
                block.append(Paragraph(f'<link href="{safe_url}">Source Link: Click here to open source</link>', link_style))
            else:
                block.append(p("Source Link: Not available", link_style))

            block.append(Spacer(1, 8))

            # Keep one news item together where possible.
            story.append(KeepTogether(block))
'''

if old_loop_start not in text:
    raise SystemExit("Could not find the existing news loop. Send me generate_local_pdf_from_db.py if this fails.")

text = text.replace(old_loop_start, new_loop_start, 1)

# Fix accidental double commas from previous patches
text = text.replace(",,", ",")

path.write_text(text, encoding="utf-8")

print("Final PDF wrapping and page-break patch applied.")
print("Backup saved here:")
print(backup)


