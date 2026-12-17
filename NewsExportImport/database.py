from pathlib import Path
import sqlite3
from datetime import datetime


DB_PATH = Path(r"E:\Python project for bot\NewsExportImport\data\trade_news.db")


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                url TEXT,
                source TEXT,
                published_date TEXT,
                category TEXT,
                country TEXT,
                trade_impact TEXT,
                sez_relevance TEXT,
                tap_relevance TEXT,
                hashtags TEXT,
                priority TEXT,
                summary TEXT,
                raw_text TEXT,
                fingerprint TEXT UNIQUE,
                is_mepz_relevant INTEGER DEFAULT 0,
                is_tamil_nadu_related INTEGER DEFAULT 0,
                is_fta_related INTEGER DEFAULT 0,
                is_logistics_related INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        ensure_columns(conn)


def ensure_columns(conn):
    existing_columns = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(articles)").fetchall()
    }

    required_columns = {
        "title": "TEXT",
        "url": "TEXT",
        "source": "TEXT",
        "published_date": "TEXT",
        "category": "TEXT",
        "country": "TEXT",
        "trade_impact": "TEXT",
        "sez_relevance": "TEXT",
        "tap_relevance": "TEXT",
        "hashtags": "TEXT",
        "priority": "TEXT",
        "summary": "TEXT",
        "raw_text": "TEXT",
        "fingerprint": "TEXT",
        "is_mepz_relevant": "INTEGER DEFAULT 0",
        "is_tamil_nadu_related": "INTEGER DEFAULT 0",
        "is_fta_related": "INTEGER DEFAULT 0",
        "is_logistics_related": "INTEGER DEFAULT 0",
        "created_at": "TEXT DEFAULT CURRENT_TIMESTAMP",
        "updated_at": "TEXT DEFAULT CURRENT_TIMESTAMP",
    }

    for column_name, column_type in required_columns.items():
        if column_name not in existing_columns:
            conn.execute(
                f"ALTER TABLE articles ADD COLUMN {column_name} {column_type}"
            )


def clean_value(value):
    if value is None:
        return ""
    return str(value).strip()


def make_fingerprint(article):
    if not isinstance(article, dict):
        article = object_to_dict(article)

    existing = clean_value(article.get("fingerprint"))
    if existing:
        return existing.lower()

    url = clean_value(article.get("url") or article.get("link"))
    if url:
        return url.lower()

    title = clean_value(article.get("title")).lower()
    source = clean_value(article.get("source")).lower()
    return f"{title}|{source}"


def object_to_dict(item):
    return {
        "title": getattr(item, "title", ""),
        "url": getattr(item, "url", getattr(item, "link", "")),
        "source": getattr(item, "source", ""),
        "published_date": getattr(item, "published_date", getattr(item, "published", "")),
        "category": getattr(item, "category", ""),
        "country": getattr(item, "country", ""),
        "trade_impact": getattr(item, "trade_impact", ""),
        "sez_relevance": getattr(item, "sez_relevance", ""),
        "tap_relevance": getattr(item, "tap_relevance", ""),
        "hashtags": getattr(item, "hashtags", ""),
        "priority": getattr(item, "priority", ""),
        "summary": getattr(item, "summary", ""),
        "raw_text": getattr(item, "raw_text", getattr(item, "content", "")),
        "fingerprint": getattr(item, "fingerprint", ""),
    }


def detect_flags(article):
    text = " ".join([
        clean_value(article.get("title")),
        clean_value(article.get("summary")),
        clean_value(article.get("trade_impact")),
        clean_value(article.get("sez_relevance")),
        clean_value(article.get("tap_relevance")),
        clean_value(article.get("hashtags")),
        clean_value(article.get("category")),
    ]).lower()

    is_mepz = int(any(word in text for word in [
        "mepz", "sez", "special economic zone", "export processing zone"
    ]))

    is_tamil_nadu = int(any(word in text for word in [
        "tamil nadu", "chennai", "tuticorin", "thoothukudi",
        "coimbatore", "tiruppur", "sriperumbudur", "hosur"
    ]))

    is_fta = int(any(word in text for word in [
        "fta", "free trade agreement", "trade agreement", "cepa", "ceca"
    ]))

    is_logistics = int(any(word in text for word in [
        "port", "shipping", "logistics", "container", "freight",
        "supply chain", "cargo", "customs", "vessel"
    ]))

    return is_mepz, is_tamil_nadu, is_fta, is_logistics


def estimate_priority(article):
    text = " ".join([
        clean_value(article.get("title")),
        clean_value(article.get("summary")),
        clean_value(article.get("trade_impact")),
        clean_value(article.get("category")),
    ]).lower()

    high_words = [
        "tariff", "ban", "sanction", "anti-dumping", "customs duty",
        "export restriction", "import restriction", "wto", "strike",
        "port delay", "policy change", "fta", "free trade agreement"
    ]

    medium_words = [
        "export", "import", "trade", "logistics", "shipping",
        "supply chain", "manufacturing", "market access"
    ]

    if any(word in text for word in high_words):
        return "High"

    if any(word in text for word in medium_words):
        return "Medium"

    return "Normal"


def save_article(article):
    if not isinstance(article, dict):
        article = object_to_dict(article)

    title = clean_value(article.get("title"))
    if not title:
        return False

    url = clean_value(article.get("url") or article.get("link"))
    source = clean_value(article.get("source"))

    published_date = clean_value(
        article.get("published_date")
        or article.get("published")
        or article.get("date")
    )

    category = clean_value(article.get("category"))
    country = clean_value(article.get("country"))

    trade_impact = clean_value(
        article.get("trade_impact")
        or article.get("Trade Impact")
    )

    sez_relevance = clean_value(
        article.get("sez_relevance")
        or article.get("SEZ Relevance")
    )

    tap_relevance = clean_value(
        article.get("tap_relevance")
        or article.get("TAP Relevance")
    )

    hashtags = clean_value(article.get("hashtags"))
    priority = clean_value(article.get("priority"))
    summary = clean_value(article.get("summary"))
    raw_text = clean_value(article.get("raw_text") or article.get("content"))

    if not priority:
        priority = estimate_priority(article)

    fingerprint = make_fingerprint(article)
    is_mepz, is_tamil_nadu, is_fta, is_logistics = detect_flags(article)

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO articles (
                title,
                url,
                source,
                published_date,
                category,
                country,
                trade_impact,
                sez_relevance,
                tap_relevance,
                hashtags,
                priority,
                summary,
                raw_text,
                fingerprint,
                is_mepz_relevant,
                is_tamil_nadu_related,
                is_fta_related,
                is_logistics_related,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(fingerprint) DO UPDATE SET
                title = excluded.title,
                url = excluded.url,
                source = excluded.source,
                published_date = excluded.published_date,
                category = excluded.category,
                country = excluded.country,
                trade_impact = excluded.trade_impact,
                sez_relevance = excluded.sez_relevance,
                tap_relevance = excluded.tap_relevance,
                hashtags = excluded.hashtags,
                priority = excluded.priority,
                summary = excluded.summary,
                raw_text = excluded.raw_text,
                is_mepz_relevant = excluded.is_mepz_relevant,
                is_tamil_nadu_related = excluded.is_tamil_nadu_related,
                is_fta_related = excluded.is_fta_related,
                is_logistics_related = excluded.is_logistics_related,
                updated_at = CURRENT_TIMESTAMP
        """, (
            title,
            url,
            source,
            published_date,
            category,
            country,
            trade_impact,
            sez_relevance,
            tap_relevance,
            hashtags,
            priority,
            summary,
            raw_text,
            fingerprint,
            is_mepz,
            is_tamil_nadu,
            is_fta,
            is_logistics,
        ))

    return True


def save_articles(articles):
    saved_count = 0

    for article in articles:
        if save_article(article):
            saved_count += 1

    return saved_count


def fetch_articles(
    search="",
    source="All",
    category="All",
    priority="All",
    date_from=None,
    date_to=None,
    limit=500
):
    query = """
        SELECT
            id,
            title,
            url,
            source,
            published_date,
            category,
            country,
            trade_impact,
            sez_relevance,
            tap_relevance,
            hashtags,
            priority,
            summary,
            is_mepz_relevant,
            is_tamil_nadu_related,
            is_fta_related,
            is_logistics_related,
            created_at,
            updated_at
        FROM articles
        WHERE 1 = 1
    """

    params = []

    if search:
        query += """
            AND (
                title LIKE ?
                OR summary LIKE ?
                OR trade_impact LIKE ?
                OR sez_relevance LIKE ?
                OR tap_relevance LIKE ?
                OR hashtags LIKE ?
                OR source LIKE ?
                OR category LIKE ?
            )
        """
        value = f"%{search}%"
        params.extend([value, value, value, value, value, value, value, value])

    if source != "All":
        query += " AND source = ?"
        params.append(source)

    if category != "All":
        query += " AND category = ?"
        params.append(category)

    if priority != "All":
        query += " AND priority = ?"
        params.append(priority)

    if date_from:
        query += " AND date(published_date) >= date(?)"
        params.append(str(date_from))

    if date_to:
        query += " AND date(published_date) <= date(?)"
        params.append(str(date_to))

    query += """
        ORDER BY
            COALESCE(published_date, created_at) DESC,
            id DESC
        LIMIT ?
    """

    params.append(limit)

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    return [dict(row) for row in rows]


def get_filter_values(column_name):
    allowed_columns = {"source", "category", "priority", "country"}

    if column_name not in allowed_columns:
        return []

    with get_connection() as conn:
        rows = conn.execute(f"""
            SELECT DISTINCT {column_name}
            FROM articles
            WHERE {column_name} IS NOT NULL
            AND TRIM({column_name}) != ''
            ORDER BY {column_name}
        """).fetchall()

    return [row[0] for row in rows]


def get_kpi_counts():
    with get_connection() as conn:
        total_news = conn.execute(
            "SELECT COUNT(*) FROM articles"
        ).fetchone()[0]

        mepz_news = conn.execute(
            "SELECT COUNT(*) FROM articles WHERE is_mepz_relevant = 1"
        ).fetchone()[0]

        tamil_nadu_news = conn.execute(
            "SELECT COUNT(*) FROM articles WHERE is_tamil_nadu_related = 1"
        ).fetchone()[0]

        fta_news = conn.execute(
            "SELECT COUNT(*) FROM articles WHERE is_fta_related = 1"
        ).fetchone()[0]

        logistics_news = conn.execute(
            "SELECT COUNT(*) FROM articles WHERE is_logistics_related = 1"
        ).fetchone()[0]

        high_priority = conn.execute(
            "SELECT COUNT(*) FROM articles WHERE priority = 'High'"
        ).fetchone()[0]

    return {
        "total_news": total_news,
        "mepz_news": mepz_news,
        "tamil_nadu_news": tamil_nadu_news,
        "fta_news": fta_news,
        "logistics_news": logistics_news,
        "high_priority": high_priority,
    }


def get_db_status():
    with get_connection() as conn:
        total_records = conn.execute(
            "SELECT COUNT(*) FROM articles"
        ).fetchone()[0]

        latest_update = conn.execute(
            "SELECT MAX(updated_at) FROM articles"
        ).fetchone()[0]

    return {
        "db_path": str(DB_PATH),
        "total_records": total_records,
        "latest_update": latest_update,
        "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


if __name__ == "__main__":
    init_db()
    status = get_db_status()

    print("SQLite database is ready.")
    print(f"Database file: {status['db_path']}")
    print(f"Total records: {status['total_records']}")
    print(f"Latest update: {status['latest_update']}")

# -------------------------------------------------
# Compatibility functions for old newsbot.py
# Do not remove these.
# newsbot.py may still call setup_database() and insert_news()
# -------------------------------------------------

def setup_database():
    init_db()


def insert_news(*args, **kwargs):
    """
    Flexible old-name function.
    It sends news into the new save_article() system.
    """

    if len(args) == 1:
        return save_article(args[0])

    if len(args) >= 2:
        return save_article(args[-1])

    if kwargs:
        return save_article(kwargs)

    return False

# -------------------------------------------------
# FINAL compatibility override for newsbot.py
# Maps old Excel/newsbot field names correctly to dashboard SQLite fields.
# -------------------------------------------------

def setup_database():
    init_db()


def insert_news(*args, **kwargs):
    if len(args) == 1 and isinstance(args[0], dict):
        data = args[0]
    elif kwargs:
        data = kwargs
    elif args and isinstance(args[-1], dict):
        data = args[-1]
    else:
        return False

    article = {
        "title": data.get("title") or data.get("Title") or "",
        "url": data.get("url") or data.get("link") or data.get("Link") or "",
        "source": data.get("source") or data.get("Source") or "",
        "published_date": (
            data.get("published_date")
            or data.get("published")
            or data.get("Published")
            or data.get("Timestamp")
            or data.get("date")
            or ""
        ),
        "category": data.get("category") or data.get("Category") or "",
        "summary": (
            data.get("summary")
            or data.get("insight_text")
            or data.get("Insight_Text")
            or ""
        ),
        "trade_impact": (
            data.get("trade_impact")
            or data.get("Trade_Economic_Impact")
            or data.get("Trade Impact")
            or ""
        ),
        "sez_relevance": (
            data.get("sez_relevance")
            or data.get("SEZ_Industrial_Relevance")
            or data.get("SEZ Relevance")
            or ""
        ),
        "tap_relevance": (
            data.get("tap_relevance")
            or data.get("TAP_Region_Relevance")
            or data.get("TAP Relevance")
            or ""
        ),
        "hashtags": data.get("hashtags") or data.get("Hashtags") or "",
        "fingerprint": data.get("fingerprint") or data.get("Fingerprint") or "",
        "raw_text": data.get("Full_Summary") or data.get("raw_text") or "",
    }

    return save_article(article)


# -------------------------------------------------
# FORCE SHARED DATABASE PATH
# Added so newsbot.py and dashboard.py use same SQLite file
# -------------------------------------------------
from pathlib import Path as _ForcedPath

FORCED_SHARED_DB_PATH = _ForcedPath(r"E:\Python project for bot\NewsExportImport\data\trade_news.db")
FORCED_SHARED_DB_PATH.parent.mkdir(parents=True, exist_ok=True)

DB_PATH = FORCED_SHARED_DB_PATH
DATABASE_PATH = FORCED_SHARED_DB_PATH
DATABASE_FILE = str(FORCED_SHARED_DB_PATH)
DB_FILE = str(FORCED_SHARED_DB_PATH)




