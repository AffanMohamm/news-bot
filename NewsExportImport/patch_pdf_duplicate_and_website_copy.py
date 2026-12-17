from pathlib import Path
import re

path = Path(r"E:\Python project for bot\NewsExportImport\generate_local_pdf_from_db.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_duplicate_website_copy_fix.py")
backup.write_text(text, encoding="utf-8")


def replace_function(source, function_name, new_code):
    start = source.find(f"def {function_name}(")
    if start == -1:
        raise SystemExit(f"Could not find function: {function_name}")

    next_def = source.find("\ndef ", start + 1)
    if next_def == -1:
        next_def = len(source)

    return source[:start] + new_code.strip() + "\n\n" + source[next_def:]


new_fetch_block = r'''
def duplicate_normalize(value):
    value = clean(value).lower()
    value = value.replace("u.k.", "uk")
    value = value.replace("u.s.", "us")
    value = value.replace("e.u.", "eu")
    value = value.replace("&", " and ")
    value = re.sub(r"https?://\S+", " ", value)
    value = re.sub(r"[^a-z0-9 ]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def row_value(row, key):
    try:
        return row[key]
    except Exception:
        return ""


def canonical_url(value):
    value = clean(value).lower()
    if not value:
        return ""
    value = value.split("#")[0].split("?")[0]
    value = value.replace("https://", "").replace("http://", "")
    value = value.replace("www.", "")
    return value.rstrip("/")


def strip_source_suffix(title, source):
    title = clean(title)
    source = clean(source)

    if source and title.lower().endswith((" - " + source).lower()):
        title = title[:-(len(source) + 3)].strip()

    return title


def important_words(value):
    value = duplicate_normalize(value)

    stop_words = {
        "the", "and", "for", "with", "from", "this", "that", "into", "will",
        "news", "says", "said", "india", "indian", "trade", "export", "exports",
        "import", "imports", "business", "market", "markets", "global", "new",
        "latest", "update", "updates", "mepz", "sez", "tap", "region",
        "government", "minister", "agreement", "deal", "pact", "fta", "free",
        "economic", "economy", "policy", "source", "today", "comes", "come"
    }

    words = set()
    for word in value.split():
        if len(word) >= 4 and word not in stop_words:
            words.add(word)

    return words


def best_summary_for_pdf(row, columns, title):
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

        if not item:
            continue

        if len(item_norm) < 35:
            continue

        # Do not repeat title as summary
        if item_norm == title_norm:
            continue

        if item_norm in title_norm or title_norm in item_norm:
            continue

        return item

    return ""


def story_family_key(row, columns):
    title = pick(row, columns, ["title", "headline", "name"])
    source = pick(row, columns, ["source", "publisher", "source_name"])
    summary = pick(row, columns, ["summary", "gemini_summary", "description", "content"])
    category = pick(row, columns, ["category", "news_category", "desk", "section"])
    hashtags = pick(row, columns, ["hashtags", "tags"])

    title = strip_source_suffix(title, source)

    combined = duplicate_normalize(
        " ".join([title, summary, category, hashtags])
    )

    has_uk = (
        "india uk" in combined
        or "uk india" in combined
        or "indiauk" in combined
        or "ukfta" in combined
        or "ceta" in combined
        or "britain" in combined
        or "british" in combined
    )

    has_eu = (
        "india eu" in combined
        or "eu india" in combined
        or "european union" in combined
        or "euratex" in combined
    )

    has_nz = (
        "india new zealand" in combined
        or "new zealand india" in combined
        or "india nz" in combined
        or "luxon" in combined
    )

    has_fta = (
        "fta" in combined
        or "free trade agreement" in combined
        or "trade agreement" in combined
        or "trade deal" in combined
        or "trade pact" in combined
        or "ceta" in combined
    )

    if has_uk and has_fta:
        return "ONE_ONLY_INDIA_UK_FTA_CETA"

    if has_eu and has_fta:
        return "ONE_ONLY_INDIA_EU_FTA"

    if has_nz and has_fta:
        return "ONE_ONLY_INDIA_NEW_ZEALAND_FTA"

    if "dgft" in combined and ("certificate" in combined or "origin" in combined or "coo" in combined):
        return "ONE_ONLY_DGFT_CERTIFICATE_OF_ORIGIN"

    if "forced labour" in combined or "forced labor" in combined:
        return "ONE_ONLY_FORCED_LABOUR_IMPORT_POLICY"

    return ""


def quality_score(row, columns):
    title = pick(row, columns, ["title", "headline", "name"])
    summary = best_summary_for_pdf(row, columns, title)
    trade_impact = pick(row, columns, ["trade_impact", "impact"])
    sez_relevance = pick(row, columns, ["sez_relevance", "industrial_relevance"])
    tap_relevance = pick(row, columns, ["tap_relevance", "region_relevance"])
    source = pick(row, columns, ["source", "publisher", "source_name"])
    url = pick(row, columns, ["url", "link", "source_url"])

    score = 0

    if title:
        score += 2
    if source:
        score += 1
    if url:
        score += 1
    if summary:
        score += 4
    if trade_impact:
        score += 3
    if sez_relevance:
        score += 3
    if tap_relevance:
        score += 3

    return score


def is_same_story(row, columns, seen_items):
    title = pick(row, columns, ["title", "headline", "name"])
    source = pick(row, columns, ["source", "publisher", "source_name"])
    url = canonical_url(pick(row, columns, ["url", "link", "source_url"]))
    summary = best_summary_for_pdf(row, columns, title)
    category = pick(row, columns, ["category", "news_category", "desk", "section"])
    hashtags = pick(row, columns, ["hashtags", "tags"])

    title = strip_source_suffix(title, source)

    family = story_family_key(row, columns)
    title_words = important_words(title)
    content_words = important_words(" ".join([title, summary, category, hashtags]))

    for old in seen_items:
        if url and old["url"] and url == old["url"]:
            return True, "same URL"

        if family and old["family"] and family == old["family"]:
            return True, "same story family: " + family

        if title_words and old["title_words"]:
            overlap = len(title_words.intersection(old["title_words"]))
            smaller = min(len(title_words), len(old["title_words"]))

            if smaller > 0 and overlap >= 4 and (overlap / smaller) >= 0.55:
                return True, "similar headline"

        if content_words and old["content_words"]:
            overlap = len(content_words.intersection(old["content_words"]))
            smaller = min(len(content_words), len(old["content_words"]))

            if smaller > 0 and overlap >= 7 and (overlap / smaller) >= 0.45:
                return True, "similar content"

    return False, ""


def make_seen_item(row, columns):
    title = pick(row, columns, ["title", "headline", "name"])
    source = pick(row, columns, ["source", "publisher", "source_name"])
    summary = best_summary_for_pdf(row, columns, title)
    category = pick(row, columns, ["category", "news_category", "desk", "section"])
    hashtags = pick(row, columns, ["hashtags", "tags"])

    title = strip_source_suffix(title, source)

    return {
        "url": canonical_url(pick(row, columns, ["url", "link", "source_url"])),
        "family": story_family_key(row, columns),
        "title_words": important_words(title),
        "content_words": important_words(" ".join([title, summary, category, hashtags])),
    }


def fetch_articles(limit=30):
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row

    tables = [r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    if "articles" not in tables:
        raise RuntimeError("articles table not found in trade_news.db")

    columns = [r["name"] for r in conn.execute("PRAGMA table_info(articles)").fetchall()]

    today_yyyy_mm_dd = datetime.now().strftime("%Y-%m-%d")
    today_dd_mm_yyyy = datetime.now().strftime("%d-%m-%Y")

    date_columns = [
        c for c in columns
        if c.lower() in [
            "date", "published", "published_at", "published_date",
            "created_at", "saved_at", "timestamp", "run_date"
        ]
    ]

    rows = []

    if date_columns:
        where = " OR ".join([f"{c} LIKE ?" for c in date_columns])
        params = []
        for _ in date_columns:
            params.append(f"%{today_yyyy_mm_dd}%")
        query = f"SELECT rowid AS _rowid, * FROM articles WHERE {where} ORDER BY rowid DESC LIMIT 250"

        try:
            rows = conn.execute(query, params).fetchall()
        except Exception:
            rows = []

        if not rows:
            params = []
            for _ in date_columns:
                params.append(f"%{today_dd_mm_yyyy}%")
            query = f"SELECT rowid AS _rowid, * FROM articles WHERE {where} ORDER BY rowid DESC LIMIT 250"

            try:
                rows = conn.execute(query, params).fetchall()
            except Exception:
                rows = []

    if not rows:
        rows = conn.execute(
            "SELECT rowid AS _rowid, * FROM articles ORDER BY rowid DESC LIMIT 250"
        ).fetchall()

    conn.close()

    # Prefer records that have the same useful content shown in website cards:
    # summary, trade impact, SEZ relevance, TAP relevance.
    rows = sorted(
        rows,
        key=lambda r: (quality_score(r, columns), row_value(r, "_rowid")),
        reverse=True,
    )

    selected = []
    seen_items = []
    removed = []

    for row in rows:
        title = pick(row, columns, ["title", "headline", "name"])
        if not clean(title):
            continue

        duplicate, reason = is_same_story(row, columns, seen_items)
        if duplicate:
            removed.append(f"{clean(title)} | Reason: {reason}")
            continue

        selected.append(row)
        seen_items.append(make_seen_item(row, columns))

        if len(selected) >= limit:
            break

    log_path = Path(r"E:\Python project for bot\NewsExportImport\pdf_duplicate_removed_log.txt")
    with open(log_path, "w", encoding="utf-8") as f:
        f.write("PDF duplicate removal log\n")
        f.write("Rule: same URL / same title / similar content / same story family skipped.\n")
        f.write("PDF does not force 30 if clean unique news are fewer.\n\n")

        if removed:
            for item in removed:
                f.write("- " + item + "\n")
        else:
            f.write("No duplicate removed.\n")

    return selected, columns
'''

text = replace_function(text, "fetch_articles", new_fetch_block)

# Make PDF summary copy the useful website summary and avoid title repetition.
text = text.replace(
    'summary = pick(row, columns, ["summary", "gemini_summary", "description", "content"])',
    'summary = best_summary_for_pdf(row, columns, title)'
)

path.write_text(text, encoding="utf-8")

print("PDF duplicate and website-copy patch applied.")
print("Backup saved here:")
print(backup)
print("Duplicate log will be here:")
print(r"E:\Python project for bot\NewsExportImport\pdf_duplicate_removed_log.txt")


