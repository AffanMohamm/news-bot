from pathlib import Path
from datetime import datetime
from openpyxl import load_workbook

from database import init_db, save_article, get_connection


EXCEL_FILE = Path(
    r"E:\Python project for bot\NewsExportImport\NewsBotOutput\Insight News bot.xlsx"
)


def clean(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return str(value).strip()


def main():
    init_db()

    if not EXCEL_FILE.exists():
        print("Excel file not found:")
        print(EXCEL_FILE)
        return

    with get_connection() as conn:
        conn.execute("DELETE FROM articles")
        try:
            conn.execute("DELETE FROM sqlite_sequence WHERE name='articles'")
        except Exception:
            pass

    wb = load_workbook(EXCEL_FILE, data_only=True)
    ws = wb.active

    headers = [clean(cell.value) for cell in ws[1]]

    saved_attempts = 0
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
            "summary": data.get("Insight_Text", ""),
            "trade_impact": data.get("Trade_Economic_Impact", ""),
            "sez_relevance": data.get("SEZ_Industrial_Relevance", ""),
            "tap_relevance": data.get("TAP_Region_Relevance", ""),
            "hashtags": data.get("Hashtags", ""),
            "fingerprint": data.get("Fingerprint", ""),
            "raw_text": data.get("Full_Summary", ""),
        }

        if save_article(article):
            saved_attempts += 1

    with get_connection() as conn:
        unique_count = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]

    print("SQLite cleaned and Excel re-import completed.")
    print(f"Excel rows processed: {saved_attempts}")
    print(f"Rows skipped: {skipped_count}")
    print(f"Unique articles now in SQLite: {unique_count}")


if __name__ == "__main__":
    main()



