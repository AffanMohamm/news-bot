import re
import time
import html
import urllib.parse
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from email.utils import parsedate_to_datetime

import feedparser

try:
    from database import init_db, save_article, get_connection
except ImportError:
    from database import init_db, save_article
    get_connection = None


INDIA_TZ = ZoneInfo("Asia/Kolkata")
MAX_AGE_DAYS = 30
MAX_ITEMS_PER_QUERY = 12


CENTRAL_SEZ_QUERIES = {
    "KASEZ - Kandla SEZ": [
        "KASEZ investment news",
        "Kandla SEZ investment news",
        "Kandla Special Economic Zone export news",
        "Kandla SEZ MoU news",
        "KASEZ development commissioner news",
        "Kandla SEZ infrastructure investment",
        "Gujarat Kandla SEZ export manufacturing",
    ],
    "SEEPZ - Mumbai": [
        "SEEPZ Mumbai investment news",
        "SEEPZ Mumbai export news",
        "SEEPZ MoU news",
        "Santacruz Electronics Export Processing Zone news",
        "SEEPZ gems jewellery export news",
        "SEEPZ development commissioner news",
        "Mumbai SEEPZ electronics manufacturing investment",
    ],
    "NSEZ - Noida": [
        "NSEZ Noida investment news",
        "Noida SEZ export news",
        "Noida Special Economic Zone MoU news",
        "NSEZ development commissioner news",
        "Noida SEZ electronics manufacturing investment",
        "Uttar Pradesh Noida SEZ export manufacturing",
    ],
    "CSEZ - Cochin": [
        "CSEZ Cochin investment news",
        "Cochin SEZ export news",
        "Cochin Special Economic Zone MoU news",
        "CSEZ development commissioner news",
        "Kerala Cochin SEZ manufacturing export",
        "Kochi SEZ investment export news",
    ],
    "VSEZ - Visakhapatnam": [
        "VSEZ Visakhapatnam investment news",
        "Visakhapatnam SEZ export news",
        "Visakhapatnam Special Economic Zone MoU news",
        "VSEZ development commissioner news",
        "Vizag SEZ investment export news",
        "Andhra Pradesh Visakhapatnam SEZ manufacturing",
    ],
    "FSEZ - Falta": [
        "FSEZ Falta investment news",
        "Falta SEZ export news",
        "Falta Special Economic Zone MoU news",
        "FSEZ development commissioner news",
        "West Bengal Falta SEZ manufacturing export",
        "Falta SEZ infrastructure investment news",
    ],
}


CATEGORY_TERMS = {
    "KASEZ - Kandla SEZ": [
        "kasez", "kandla sez", "kandla special economic zone",
        "kandla", "gandhidham", "kutch"
    ],
    "SEEPZ - Mumbai": [
        "seepz", "santacruz electronics export processing zone",
        "mumbai sez", "andheri"
    ],
    "NSEZ - Noida": [
        "nsez", "noida sez", "noida special economic zone",
        "noida"
    ],
    "CSEZ - Cochin": [
        "csez", "cochin sez", "cochin special economic zone",
        "kochi sez", "kochi", "cochin"
    ],
    "VSEZ - Visakhapatnam": [
        "vsez", "visakhapatnam sez", "visakhapatnam special economic zone",
        "vizag sez", "visakhapatnam", "vizag"
    ],
    "FSEZ - Falta": [
        "fsez", "falta sez", "falta special economic zone",
        "falta"
    ],
}


RELEVANCE_TERMS = [
    "sez", "special economic zone", "export", "investment", "invest",
    "mou", "memorandum", "manufacturing", "industry", "infrastructure",
    "unit", "approval", "development commissioner", "customs", "logistics",
    "employment", "industrial", "factory", "project"
]


def clean_html(value):
    value = html.unescape(str(value or ""))
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def normalize(value):
    value = clean_html(value).lower()
    value = re.sub(r"[^a-z0-9 ]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def any_term(text, terms):
    text = normalize(text)
    return any(normalize(term) in text for term in terms)


def parse_published(entry):
    raw = entry.get("published") or entry.get("updated") or ""

    if not raw:
        return None

    try:
        dt = parsedate_to_datetime(raw)

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        return dt.astimezone(INDIA_TZ)

    except Exception:
        return None


def is_recent(dt):
    if dt is None:
        return False

    now = datetime.now(INDIA_TZ)
    cutoff = now - timedelta(days=MAX_AGE_DAYS)

    return cutoff <= dt <= now


def title_key(value):
    value = normalize(value)
    words = value.split()

    stop_words = {
        "the", "a", "an", "of", "to", "in", "on", "for", "and",
        "with", "from", "by", "at", "as", "is", "are", "new", "latest"
    }

    words = [word for word in words if word not in stop_words]

    return " ".join(words[:14])


def load_existing_signatures():
    existing_titles = set()
    existing_urls = set()

    if get_connection is None:
        return existing_titles, existing_urls

    try:
        with get_connection() as conn:
            rows = conn.execute("SELECT title, url FROM articles").fetchall()

        for row in rows:
            try:
                title = row["title"]
                url = row["url"]
            except Exception:
                title = row[0]
                url = row[1]

            if title:
                existing_titles.add(title_key(title))

            if url:
                existing_urls.add(str(url).strip())

    except Exception as error:
        print("Duplicate check skipped:", error)

    return existing_titles, existing_urls


def google_news_rss(query):
    if "when:" not in query.lower():
        query = query + " when:30d"

    encoded = urllib.parse.quote_plus(query)
    return f"https://news.google.com/rss/search?q={encoded}&hl=en-IN&gl=IN&ceid=IN:en"


def is_relevant_to_sez(category_name, title, summary):
    text = normalize(title + " " + summary)

    if not any_term(text, CATEGORY_TERMS[category_name]):
        return False

    if not any_term(text, RELEVANCE_TERMS):
        return False

    return True


def fetch_query(category_name, query):
    url = google_news_rss(query)
    feed = feedparser.parse(url)

    items = []

    for entry in feed.entries[:MAX_ITEMS_PER_QUERY]:
        title = clean_html(entry.get("title", ""))
        link = entry.get("link", "")
        summary = clean_html(entry.get("summary", ""))
        published_dt = parse_published(entry)

        if not title or not link:
            continue

        if not is_recent(published_dt):
            continue

        if not is_relevant_to_sez(category_name, title, summary):
            continue

        source = "Google News"

        try:
            if hasattr(entry, "source") and entry.source:
                source = clean_html(entry.source.get("title", "Google News"))
        except Exception:
            pass

        if not summary:
            summary = title

        items.append({
            "title": title,
            "url": link,
            "source": source,
            "published_date": published_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "summary": summary,
        })

    return items


def save_items(category_name, items, existing_titles, existing_urls):
    saved = 0
    skipped = 0

    for item in items:
        title = item["title"]
        url = item["url"]
        key = title_key(title)

        if url in existing_urls:
            skipped += 1
            continue

        if key in existing_titles:
            skipped += 1
            continue

        article = {
            "title": title,
            "url": url,
            "source": item["source"],
            "published_date": item["published_date"],
            "category": category_name,
            "summary": item["summary"],
            "trade_impact": "",
            "sez_relevance": "",
            "tap_relevance": "",
            "hashtags": "#CentralSEZ #SEZNews #ExportZones",
            "raw_text": "Central SEZ 30 Day Collector",
        }

        result = save_article(article)

        if result:
            saved += 1
            existing_titles.add(key)
            existing_urls.add(url)
        else:
            skipped += 1

    return saved, skipped


def main():
    init_db()

    existing_titles, existing_urls = load_existing_signatures()

    total_saved = 0
    total_skipped = 0

    print("=" * 70)
    print("Central SEZ 30 Day Collector")
    print("=" * 70)

    for category_name, queries in CENTRAL_SEZ_QUERIES.items():
        print("")
        print("SEZ:", category_name)

        sez_saved = 0
        sez_skipped = 0

        for query in queries:
            print("Searching:", query)

            try:
                items = fetch_query(category_name, query)
            except Exception as error:
                print("Search failed:", error)
                continue

            saved, skipped = save_items(
                category_name,
                items,
                existing_titles,
                existing_urls,
            )

            sez_saved += saved
            sez_skipped += skipped

            time.sleep(1)

        print("Saved:", sez_saved, "| Duplicate/Skipped:", sez_skipped)

        total_saved += sez_saved
        total_skipped += sez_skipped

    print("")
    print("=" * 70)
    print("Central SEZ collection finished.")
    print("Total saved:", total_saved)
    print("Total duplicate/skipped:", total_skipped)
    print("=" * 70)


if __name__ == "__main__":
    main()
