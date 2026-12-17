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

STRICT_TODAY_ONLY = False
MAX_AGE_HOURS = 72
MAX_ITEMS_PER_QUERY = 10


FTA_QUERIES = {
    "FTA - EU / Germany": [
        "India EU FTA trade agreement Germany",
        "India Germany trade tariff export regulation",
        "India EU free trade agreement market access",
    ],
    "FTA - United Kingdom": [
        "India UK FTA trade agreement latest",
        "UK India free trade agreement implementation",
        "India United Kingdom trade deal export tariff",
    ],
    "FTA - United States": [
        "India US trade agreement tariff export import",
        "India United States trade deal market access",
        "India US interim trade deal tariff",
    ],
    "FTA - UAE / Middle East": [
        "India UAE CEPA trade export import",
        "India Middle East trade corridor export",
        "India GCC trade agreement tariff",
    ],
    "FTA - Australia": [
        "India Australia ECTA trade agreement",
        "India Australia FTA export tariff",
    ],
    "FTA - Japan": [
        "India Japan trade agreement investment manufacturing",
        "India Japan CEPA export import",
    ],
    "FTA - South Korea": [
        "India South Korea CEPA trade semiconductor",
        "India Korea trade agreement export import",
    ],
    "FTA - ASEAN": [
        "India ASEAN FTA review trade agreement",
        "India ASEAN trade import export tariff",
    ],
    "FTA - EFTA": [
        "India EFTA trade agreement investment",
        "India Switzerland Norway EFTA trade deal",
    ],
    "FTA - Latin America": [
        "India Latin America trade agreement critical minerals",
        "India Brazil Chile Peru trade critical minerals",
    ],
}


MEPZ_TAP_QUERIES = {
    "MEPZ / TAP - Investment": [
        "Tamil Nadu investment manufacturing export Chennai",
        "Tamil Nadu data centre investment manufacturing",
        "Chennai industrial investment export manufacturing",
        "Puducherry industrial investment export",
    ],
    "MEPZ / TAP - MoU Partnership": [
        "Tamil Nadu MoU investment manufacturing export",
        "Chennai MoU industrial partnership investment",
        "Tamil Nadu government MoU industry investment",
        "Puducherry MoU industrial investment",
    ],
    "MEPZ / TAP - Govt Policies": [
        "Tamil Nadu export policy government notification industry",
        "Tamil Nadu industrial policy manufacturing export",
        "India SEZ policy reform Tamil Nadu export",
        "DGFT customs GST export policy Tamil Nadu",
    ],
    "MEPZ / TAP - Tamil Nadu": [
        "Tamil Nadu export import trade news",
        "Chennai port export import trade news",
        "Tamil Nadu manufacturing industry export news",
        "Puducherry export industry trade news",
    ],
    "MEPZ / TAP - Trade Updates": [
        "Tamil Nadu trade export import logistics",
        "Chennai logistics export import port",
        "Tamil Nadu supply chain export manufacturing",
    ],
}


INDIA_QUERIES = {
    "India - Exports Imports": [
        "India export import trade latest news",
        "India trade deficit export import latest",
        "India merchandise exports imports latest",
    ],
    "India - Policy Compliance": [
        "India trade policy customs tariff DGFT latest",
        "India export policy DGFT customs notification",
        "India WTO tariff customs trade policy",
    ],
    "India - Manufacturing": [
        "India manufacturing export semiconductor electronics latest",
        "India pharma manufacturing export import latest",
        "India electronics manufacturing investment export",
    ],
    "India - Logistics": [
        "India logistics port shipping export import latest",
        "India container cargo port export import news",
        "India supply chain logistics trade news",
    ],
    "India - Economy Finance": [
        "India rupee RBI export import trade latest",
        "India economy trade finance export latest",
        "India investment trade economy latest",
    ],
}


CENTRAL_SEZ_QUERIES = {
    "KASEZ - Kandla SEZ": [
        "Kandla SEZ investment export news",
        "KASEZ Gujarat special economic zone news",
        "Kandla special economic zone trade investment",
        "Gujarat SEZ Kandla export industry news",
    ],
    "SEEPZ - Mumbai": [
        "SEEPZ Mumbai export news investment",
        "Santacruz Electronics Export Processing Zone news",
        "SEEPZ gems jewellery electronics export news",
        "Mumbai SEZ export investment news",
    ],
    "NSEZ - Noida": [
        "Noida SEZ export investment news",
        "NSEZ Noida special economic zone news",
        "Noida special economic zone electronics export",
        "Uttar Pradesh SEZ Noida investment news",
    ],
    "CSEZ - Cochin": [
        "Cochin SEZ export investment news",
        "CSEZ Kerala special economic zone news",
        "Kochi SEZ export industry investment",
        "Kerala SEZ Cochin trade news",
    ],
    "VSEZ - Visakhapatnam": [
        "Visakhapatnam SEZ export investment news",
        "VSEZ Andhra Pradesh special economic zone news",
        "Vizag SEZ export industry investment",
        "Andhra Pradesh SEZ Visakhapatnam trade news",
    ],
    "FSEZ - Falta": [
        "Falta SEZ export investment news",
        "FSEZ West Bengal special economic zone news",
        "Falta special economic zone trade investment",
        "West Bengal SEZ Falta export news",
    ],
}


FTA_REGION_TERMS = {
    "FTA - EU / Germany": ["european union", "eu", "germany", "german", "berlin", "brussels"],
    "FTA - United Kingdom": ["uk", "u.k.", "united kingdom", "britain", "british", "london"],
    "FTA - United States": ["us", "u.s.", "usa", "united states", "america", "american", "washington"],
    "FTA - UAE / Middle East": ["uae", "dubai", "abu dhabi", "middle east", "gcc", "cepa"],
    "FTA - Australia": ["australia", "australian", "ecta"],
    "FTA - Japan": ["japan", "japanese", "tokyo"],
    "FTA - South Korea": ["south korea", "korea", "korean", "seoul", "samsung", "sk hynix"],
    "FTA - ASEAN": ["asean", "singapore", "malaysia", "thailand", "vietnam", "indonesia", "philippines"],
    "FTA - EFTA": ["efta", "switzerland", "norway", "iceland", "liechtenstein"],
    "FTA - Latin America": ["latin america", "brazil", "argentina", "chile", "peru", "mexico", "lithium", "critical mineral"],
}


FTA_COMMON_TERMS = [
    "fta", "free trade agreement", "trade agreement", "trade deal",
    "tariff", "market access", "customs duty", "trade pact", "cepa"
]

REGION_TERMS = [
    "mepz", "tap region", "tamil nadu", "chennai", "tambaram",
    "puducherry", "andaman", "sez", "special economic zone"
]

INVESTMENT_TERMS = [
    "investment", "invest", "capital", "project", "plant", "factory",
    "data centre", "data center", "semiconductor", "electronics",
    "industrial park", "manufacturing hub", "greenfield", "expansion"
]

MOU_TERMS = [
    "mou", "memorandum", "agreement", "partnership", "collaboration",
    "joint venture", "tie-up", "alliance"
]

POLICY_TERMS = [
    "government", "policy", "rules", "notification", "scheme",
    "tariff", "customs", "gst", "wto", "compliance", "regulation",
    "ministry", "dgft", "commerce ministry", "rbi"
]

TRADE_TERMS = [
    "export", "import", "trade", "fta", "shipment", "customs",
    "logistics", "supply chain", "port", "rupee", "tariff"
]

INDIA_TERMS = ["india", "indian", "bharat", "new delhi"]


def clean_html(value):
    value = html.unescape(str(value or ""))
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def normalize(value):
    value = clean_html(value).lower()
    value = value.replace("india-us", "india us")
    value = value.replace("us-india", "us india")
    value = value.replace("uk-india", "uk india")
    value = value.replace("india-uk", "india uk")
    value = re.sub(r"[^a-z0-9 .]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def term_found(text, term):
    text = normalize(text)
    term = normalize(term)

    if not term:
        return False

    if term in ["us", "uk", "eu"]:
        return re.search(rf"\b{re.escape(term)}\b", text) is not None

    return term in text


def any_term(text, terms):
    return any(term_found(text, term) for term in terms)


def article_text(title, summary):
    return normalize(f"{title} {summary}")


def category_is_relevant(category_name, title, summary):
    text = article_text(title, summary)

    if category_name.startswith("FTA -"):
        region_terms = FTA_REGION_TERMS.get(category_name, [])

        if not any_term(text, region_terms):
            return False

        if not any_term(text, FTA_COMMON_TERMS):
            return False

        return True

    if category_name == "MEPZ / TAP - Investment":
        return any_term(text, REGION_TERMS) and any_term(text, INVESTMENT_TERMS)

    if category_name == "MEPZ / TAP - MoU Partnership":
        return any_term(text, REGION_TERMS) and any_term(text, MOU_TERMS)

    if category_name == "MEPZ / TAP - Govt Policies":
        return any_term(text, REGION_TERMS) and any_term(text, POLICY_TERMS)

    if category_name == "MEPZ / TAP - Tamil Nadu":
        return any_term(text, ["tamil nadu", "chennai", "puducherry", "tambaram"])

    if category_name == "MEPZ / TAP - Trade Updates":
        return any_term(text, REGION_TERMS) and any_term(text, TRADE_TERMS)

    if category_name.startswith("India -"):
        if not any_term(text, INDIA_TERMS):
            return False

        if category_name == "India - Exports Imports":
            return any_term(text, ["export", "import", "trade deficit", "shipment", "merchandise"])
        if category_name == "India - Policy Compliance":
            return any_term(text, POLICY_TERMS)
        if category_name == "India - Manufacturing":
            return any_term(text, ["manufacturing", "factory", "plant", "semiconductor", "electronics", "pharma", "textile", "automobile", "ev"])
        if category_name == "India - Logistics":
            return any_term(text, ["logistics", "port", "shipping", "freight", "container", "supply chain", "warehouse", "cargo"])
        if category_name == "India - Economy Finance":
            return any_term(text, ["economy", "finance", "rupee", "rbi", "inflation", "capital", "investment", "market", "bank"])

    if category_name == "KASEZ - Kandla SEZ":
        return any_term(text, ["kandla sez", "kasez", "kandla special economic zone", "gandhidham", "kutch"])
    if category_name == "SEEPZ - Mumbai":
        return any_term(text, ["seepz", "santacruz electronics export processing zone", "mumbai sez", "andheri"])
    if category_name == "NSEZ - Noida":
        return any_term(text, ["noida sez", "nsez", "noida special economic zone"])
    if category_name == "CSEZ - Cochin":
        return any_term(text, ["cochin sez", "csez", "kochi sez", "cochin special economic zone"])
    if category_name == "VSEZ - Visakhapatnam":
        return any_term(text, ["visakhapatnam sez", "vsez", "vizag sez", "visakhapatnam special economic zone"])
    if category_name == "FSEZ - Falta":
        return any_term(text, ["falta sez", "fsez", "falta special economic zone"])

    return False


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

    if STRICT_TODAY_ONLY:
        return dt.date() == now.date()

    cutoff = now - timedelta(hours=MAX_AGE_HOURS)
    return dt >= cutoff


def title_key(value):
    value = normalize(value)

    words = value.split()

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
        print("Existing duplicate check skipped:", error)

    return existing_titles, existing_urls


def google_news_rss(query):
    # Keep results fresh. Google News understands when:3d in search query.
    if "when:" not in query.lower():
        query = query + " when:3d"

    encoded = urllib.parse.quote_plus(query)
    return f"https://news.google.com/rss/search?q={encoded}&hl=en-IN&gl=IN&ceid=IN:en"


def fetch_query(query, category_name):
    feed_url = google_news_rss(query)
    feed = feedparser.parse(feed_url)

    items = []

    for entry in feed.entries[:MAX_ITEMS_PER_QUERY]:
        title = clean_html(entry.get("title", ""))
        link = entry.get("link", "")
        summary = clean_html(entry.get("summary", ""))
        published_dt = parse_published(entry)

        if not title or not link:
            continue

        if not is_recent(published_dt):
            print("Old or missing date skipped:", title)
            continue

        if not category_is_relevant(category_name, title, summary):
            print("Irrelevant for category skipped:", title)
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


def save_items(items, desk_name, category_name, hashtags, existing_titles, existing_urls):
    saved_count = 0
    skipped_count = 0

    for item in items:
        item_url = str(item.get("url", "")).strip()
        item_title = str(item.get("title", "")).strip()
        item_title_key = title_key(item_title)

        if not item_url or not item_title:
            skipped_count += 1
            continue

        if item_url in existing_urls:
            print("Duplicate URL skipped:", item_title)
            skipped_count += 1
            continue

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


def run_desk(desk_title, query_map, hashtags_prefix, existing_titles, existing_urls):
    print("")
    print("=" * 70)
    print(desk_title)
    print("=" * 70)

    total_saved = 0
    total_skipped = 0

    for category_name, queries in query_map.items():
        category_saved = 0
        category_skipped = 0

        print("")
        print(f"Category: {category_name}")

        for query in queries:
            print(f"Searching: {query}")

            try:
                items = fetch_query(query, category_name)
            except Exception as error:
                print(f"Search failed: {error}")
                continue

            hashtags = f"{hashtags_prefix} #{category_name.replace(' ', '').replace('/', '').replace('-', '')}"

            saved, skipped = save_items(
                items,
                desk_title,
                category_name,
                hashtags,
                existing_titles,
                existing_urls,
            )

            category_saved += saved
            category_skipped += skipped
            time.sleep(1)

        print(f"Saved: {category_saved} | Duplicate/Skipped: {category_skipped}")

        total_saved += category_saved
        total_skipped += category_skipped

    print("")
    print(f"{desk_title} completed.")
    print(f"Total saved: {total_saved}")
    print(f"Total duplicate/skipped: {total_skipped}")

    return total_saved, total_skipped


def main():
    init_db()

    existing_titles, existing_urls = load_existing_signatures()

    grand_saved = 0
    grand_skipped = 0

    desks = [
        ("FTA Desk", FTA_QUERIES, "#FTA #TradeAgreement #MEPZ #TradeIntelligence"),
        ("MEPZ TAP Desk", MEPZ_TAP_QUERIES, "#MEPZ #TAPRegion #TamilNadu #TradeIntelligence"),
        ("India Desk", INDIA_QUERIES, "#IndiaTrade #ExportImport #TradeIntelligence"),
        ("Central SEZ Desk", CENTRAL_SEZ_QUERIES, "#CentralSEZ #SEZNews #ExportZones"),
    ]

    for desk_title, query_map, hashtags_prefix in desks:
        saved, skipped = run_desk(
            desk_title,
            query_map,
            hashtags_prefix,
            existing_titles,
            existing_urls,
        )
        grand_saved += saved
        grand_skipped += skipped

    print("")
    print("=" * 70)
    print("Desk collector finished.")
    print(f"Grand total saved: {grand_saved}")
    print(f"Grand total duplicate/skipped: {grand_skipped}")
    print("=" * 70)


if __name__ == "__main__":
    main()
