
import sqlite3
import re
from pathlib import Path

DB_PATH = Path(r"E:\Python project for bot\NewsExportImport\data\trade_news.db")

def clean_text(value):
    if value is None:
        return ""
    return str(value).strip()

def title_key(value):
    value = clean_text(value).lower()
    value = re.sub(r"[^a-z0-9 ]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()

    stop_words = {
        "the", "a", "an", "of", "to", "in", "on", "for", "and",
        "with", "from", "by", "at", "as", "is", "are", "new", "latest"
    }

    words = [word for word in value.split() if word not in stop_words]
    return " ".join(words[:14])

def main():
    if not DB_PATH.exists():
        print("Database not found:", DB_PATH)
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    columns = [row[1] for row in conn.execute("PRAGMA table_info(articles)").fetchall()]

    if "id" not in columns or "title" not in columns:
        print("articles table does not have required columns.")
        conn.close()
        return

    url_column = "url" if "url" in columns else None

    select_cols = "id, title"
    if url_column:
        select_cols += ", url"

    rows = conn.execute(
        f"SELECT {select_cols} FROM articles ORDER BY id DESC"
    ).fetchall()

    seen = set()
    delete_ids = []

    for row in rows:
        title = clean_text(row["title"])
        url = clean_text(row["url"]) if url_column else ""

        key = url if url else title_key(title)

        if not key:
            continue

        if key in seen:
            delete_ids.append(row["id"])
        else:
            seen.add(key)

    for article_id in delete_ids:
        conn.execute("DELETE FROM articles WHERE id = ?", (article_id,))

    conn.commit()

    total = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]

    conn.close()

    print("Duplicate cleaning completed.")
    print("Deleted duplicate rows:", len(delete_ids))
    print("Remaining articles:", total)

if __name__ == "__main__":
    main()



