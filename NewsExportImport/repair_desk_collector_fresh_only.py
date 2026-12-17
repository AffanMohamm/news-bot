from pathlib import Path

path = Path(r"E:\Python project for bot\NewsExportImport\desk_collector.py")
text = path.read_text(encoding="utf-8")

# 1. Make database import safer and include get_connection for duplicate checking.
text = text.replace(
    "from database import init_db, save_article",
    """try:
    from database import init_db, save_article, get_connection
except ImportError:
    from database import init_db, save_article
    get_connection = None"""
)

# 2. Add strict freshness settings.
text = text.replace(
    "MAX_AGE_DAYS = 3",
    """MAX_AGE_DAYS = 1
MAX_AGE_HOURS = 30
STRICT_TODAY_ONLY = True"""
)

# 3. Replace parse_published function.
start = text.find("def parse_published(entry):")
end = text.find("def is_recent(dt):", start)

if start == -1 or end == -1:
    raise SystemExit("Could not find parse_published block.")

new_parse = r'''def parse_published(entry):
    raw = entry.get("published") or entry.get("updated") or ""

    # If Google News does not give date, do not assume it is today.
    # This avoids old news entering the website.
    if not raw:
        return None

    try:
        dt = parsedate_to_datetime(raw)

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        return dt.astimezone(INDIA_TZ)

    except Exception:
        return None


'''

text = text[:start] + new_parse + text[end:]


# 4. Replace is_recent function.
start = text.find("def is_recent(dt):")
end = text.find("def google_news_rss(query):", start)

if start == -1 or end == -1:
    raise SystemExit("Could not find is_recent block.")

new_recent = r'''def is_recent(dt):
    if dt is None:
        return False

    now = datetime.now(INDIA_TZ)

    # Strict mode: save only today's news according to Indian time.
    if STRICT_TODAY_ONLY:
        return dt.date() == now.date()

    # Backup mode if you later set STRICT_TODAY_ONLY = False.
    cutoff = now - timedelta(hours=MAX_AGE_HOURS)
    return dt >= cutoff


def normalize_title(value):
    value = clean_html(value).lower()
    value = re.sub(r"[^a-z0-9 ]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def title_key(value):
    words = normalize_title(value).split()

    # Remove small common words so similar titles match better.
    stop_words = {
        "the", "a", "an", "of", "to", "in", "on", "for", "and",
        "with", "from", "by", "at", "as", "is", "are", "after",
        "before", "new", "latest", "update"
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
            rows = conn.execute(
                "SELECT title, url FROM articles"
            ).fetchall()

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
        print("Existing duplicate check skipped:", error)

    return existing_titles, existing_urls


'''

text = text[:start] + new_recent + text[end:]


# 5. Replace save_items function with strict duplicate check.
start = text.find("def save_items(items, desk_name, category_name, hashtags):")
end = text.find("def run_desk(desk_title, query_map, hashtags_prefix):", start)

if start == -1 or end == -1:
    raise SystemExit("Could not find save_items block.")

new_save = r'''def save_items(items, desk_name, category_name, hashtags):
    saved_count = 0
    skipped_count = 0

    existing_titles, existing_urls = load_existing_signatures()

    for item in items:
        item_url = str(item.get("url", "")).strip()
        item_title = str(item.get("title", "")).strip()
        item_title_key = title_key(item_title)

        if not item_url or not item_title:
            skipped_count += 1
            continue

        # Skip duplicate URL already in SQLite.
        if item_url in existing_urls:
            print("Duplicate URL skipped:", item_title)
            skipped_count += 1
            continue

        # Skip duplicate/similar title already in SQLite.
        if item_title_key in existing_titles:
            print("Duplicate title skipped:", item_title)
            skipped_count += 1
            continue

        article = {
            "title": item["title"],
            "url": item["url"],
            "source": item["source"],
            "published_date": item["published_date"],
            "category": category_name,
            "summary": item["summary"],
            "trade_impact": "",
            "sez_relevance": "",
            "tap_relevance": "",
            "hashtags": hashtags,
            "raw_text": desk_name,
        }

        saved = save_article(article)

        if saved:
            saved_count += 1
            existing_urls.add(item_url)
            existing_titles.add(item_title_key)
        else:
            skipped_count += 1

    return saved_count, skipped_count


'''

text = text[:start] + new_save + text[end:]


path.write_text(text, encoding="utf-8")

print("desk_collector.py repaired.")
print("Now it saves only today's news and skips duplicate URLs/titles.")



