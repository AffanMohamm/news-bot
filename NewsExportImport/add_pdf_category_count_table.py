from pathlib import Path

path = Path(r"E:\Python project for bot\NewsExportImport\generate_pdf_from_sqlite.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_category_count_table.py")
backup.write_text(text, encoding="utf-8")

# Add Table imports if missing
text = text.replace(
    "from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether",
    "from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether, Table, TableStyle"
)

insert_after = '''    story.append(
        Paragraph(
            f"End-of-day compilation of main newsbot Gemini-summarised trade intelligence updates only. Total news items: {total_news}.",
            body_style,
        )
    )
'''

table_block = '''    # Category count table at the beginning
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

'''

if "count_table_data = [[\"Category\", \"News Count\"]]" not in text:
    if insert_after not in text:
        raise SystemExit("Could not find PDF introduction block. Category table not inserted.")
    text = text.replace(insert_after, insert_after + "\n" + table_block, 1)

path.write_text(text, encoding="utf-8")

print("Category count table added to PDF.")
print("Backup saved here:")
print(backup)



