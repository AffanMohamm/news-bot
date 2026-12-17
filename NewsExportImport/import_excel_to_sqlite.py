from pathlib import Path
from openpyxl import load_workbook

from database import init_db, save_article


EXCEL_FILE = Path(
    r"E:\Python project for bot\NewsExportImport\NewsBotOutput\Insight News bot.xlsx"
)


def clean(value):
    if value is None:
        return ""
    return str(value).strip()


def main():
    init_db()

    if not EXCEL_FILE.exists():
        print("Excel file not found:")
        print(EXCEL_FILE)
        return

    wb = load_workbook(EXCEL_FILE, data_only=True)
    ws = wb.active

    headers = []
    for cell in ws[1]:
        headers.append(clean(cell.value))

    saved_count = 0
    skipped_count = 0

    for row in ws.iter_rows(min_row=2, values_only=True):
        data = {}

        for index, header in enumerate(headers):
            if header:
                data[header] = clean(row[index]) if index < len(row) else ""

        title = data.get("Title", "")

        if not title:
            skipped_count += 1
            continue

        article = {
            "title": data.get("Title", ""),
            "url": data.get("Link", ""),
            "source": data.get("Source", ""),
            "published_date": data.get("Published", "") or data.get("Timestamp", ""),
            "category": data.get("Category", ""),
            "summary": data.get("Insight_Text", "") or data.get("Full_Summary", ""),
            "trade_impact": data.get("Trade_Economic_Impact", ""),
            "sez_relevance": data.get("SEZ_Industrial_Relevance", ""),
            "tap_relevance": data.get("TAP_Region_Relevance", ""),
            "hashtags": data.get("Hashtags", ""),
            "fingerprint": data.get("Fingerprint", ""),
            "raw_text": data.get("Full_Summary", ""),
        }

        if save_article(article):
            saved_count += 1

    print("Excel import completed.")
    print(f"Excel file: {EXCEL_FILE}")
    print(f"Rows saved into SQLite: {saved_count}")
    print(f"Rows skipped: {skipped_count}")


if __name__ == "__main__":
    main()



