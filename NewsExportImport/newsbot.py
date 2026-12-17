
#16-06-2026 Upadated code

# -*- coding: utf-8 -*-
from __future__ import annotations

import argparse
import difflib
import hashlib
import html
import json
import re
import time
import urllib.parse
from dataclasses import dataclass
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set
from googlenewsdecoder import gnewsdecoder

import requests
from openpyxl import Workbook, load_workbook
from database import setup_database, insert_news

from database import init_db, save_articles

try:
    import feedparser
except ImportError:
    feedparser = None


# ============================================================
# CHANGE ONLY THESE TWO VALUES
# ============================================================

TEAMS_WEBHOOK_URL = "https://default01fee4b5caf24ae8b2ca49cb0024bc.42.environment.api.powerplatform.com:443/powerautomate/automations/direct/cu/00/workflows/c1fb4e992095475cb1f5ad1e234a5171/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=tDvD_vMgYSJAyn-TYboTODnFI8fJrdzQA6xTaLhYLks"

# GEMINI_API_KEYS = [
#     FIRST_GEMINI_API_KEY = "AIzaSyAYZwW6C_4csF0aAn8dzm3NlQVVMqsz61c",
#     SECOND_GEMINI_API_KEY = "AIzaSyCg4KYPR8COqxmVWdHQj5pvxADF7h2u9RM" #Another GEMINI_API_KEY 
# ]

GEMINI_API_KEYS = [
    "AIzaSyAYZwW6C_4csF0aAn8dzm3NlQVVMqsz61c",
    "AIzaSyCg4KYPR8COqxmVWdHQj5pvxADF7h2u9RM",
]

GEMINI_API_KEY = GEMINI_API_KEYS[0]
# ============================================================
# SETTINGS
# ============================================================

EXCEL_FILE = r"E:\Python project for bot\NewsExportImport\NewsBotOutput\Insight News bot.xlsx"
OUTPUT_DIR = r"E:\Python project for bot\NewsExportImport\NewsBotOutput"

MAX_ARTICLE_AGE_HOURS = 24
MAX_GEMINI_SUMMARIES_PER_DAY = 32
MAX_NEWS_PER_DAY = 32
MAX_NEWS_PER_RUN = 15
MAX_NEWS_PER_CATEGORY = 3
RUN_INTERVAL_SECONDS = 900
DUPLICATE_HISTORY_DAYS = 14

NEWS_SLOTS = [
    {
        "id": "regular_run",
        "label": "ðŸ“° Trade Intelligence Update",
        "start": "00:00",
        "cutoff": "23:59",
        "limit": 10,
    },
]

GEMINI_MODEL_CANDIDATES = [
    "gemini-3.1-flash-lite",
    "gemini-3.0-flash",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
]

RSS_FEEDS = [
    "https://news.google.com/rss/search?q=export+import+trade+sez+India+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=India+trade+policy+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=India+export+import+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=India+FTA+trade+agreement+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=India+customs+duty+tariff+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=India+anti-dumping+QCO+BIS+compliance+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=India+logistics+shipping+port+cargo+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=India+freight+container+warehouse+supply+chain+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=Gati+Shakti+industrial+corridor+India+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=India+FDI+foreign+investment+manufacturing+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=India+forex+rupee+dollar+gold+oil+trade+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=India+manufacturing+industrial+cluster+PLI+scheme+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=India+semiconductor+electronics+exports+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=India+green+hydrogen+carbon+tax+ESG+trade+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://www.thehindubusinessline.com/feeder/default.rss",
    "https://economictimes.indiatimes.com/rssfeedsdefault.cms",
    "https://www.financialexpress.com/business/feed/",
    "https://pib.gov.in/rss.aspx",
    "https://feeds.bbci.co.uk/news/business/rss.xml",
]

INCLUDE_KEYWORDS = [
    "export", "exports", "import", "imports", "trade", "sez", "special economic zone",
    "free trade", "fta", "cepa", "ceca", "trade agreement", "market access",
    "tariff", "duty", "customs", "anti-dumping", "dumping", "qco", "bis", "compliance",
    "logistics", "freight", "shipping", "port", "cargo", "container", "warehouse",
    "warehousing", "corridor", "gati shakti", "supply chain",
    "fdi", "foreign investment", "investment", "forex", "rupee", "dollar", "gold",
    "oil", "commodity", "manufacturing", "industrial", "cluster", "industrial park",
    "pli", "scheme", "incentive", "semiconductor", "electronics", "textile",
    "gems", "jewellery", "jewelry", "pharma", "automobile", "green hydrogen",
    "carbon tax", "esg", "digital trade", "e-commerce", "trade deficit",
]

EXCLUDE_KEYWORDS = [
    "movie", "film", "actor", "actress", "celebrity", "music", "trailer",
    "box office", "bollywood", "hollywood", "ott", "web series",
    "cricket", "ipl", "football", "tennis", "score", "match", "tournament",
    "wedding", "married", "divorce", "relationship", "fashion", "lifestyle",
    "recipe", "astrology", "horoscope", "viral", "photos", "video",
    "murder", "rape", "crime", "police", "arrest", "bail", "scam",
    "exam", "admission", "result", "upsc", "scholarship", 
    "stock market", "sensex", "nifty", "shares", "share price",
    "ipo", "drhp", "stock trader", "trading", "jumps", "falls",
    "real estate", "luxury cars", "superbikes",
    "weather", "monsoon", "rainfall",
]
TOPIC_PATTERNS = {
    "rupee": ["rupee", "forex", "currency", "dollar"],
    "fta": ["fta", "free trade agreement", "trade pact", "trade deal"],
    "exports": ["export", "exports", "shipment"],
    "customs": ["customs", "duty", "tariff"],
    "logistics": ["shipping", "cargo", "container", "logistics", "warehouse"],
    "ports": ["port", "harbour", "terminal"],
    "electronics": ["electronics", "iphone", "mobile manufacturing"],
    "semiconductor": ["semiconductor", "chip"],
    "ev": ["ev", "electric vehicle"],
    "solar": ["solar", "renewable"],
    "defence": ["defence", "aerospace"],
    "investment": ["investment", "factory", "plant", "capex"],
    "sez": ["sez", "special economic zone"],
    "dgft": ["dgft"],
    "scomet": ["scomet"],
    "manufacturing": ["manufacturing", "industrial"],
    "textiles": ["textile", "garment"],
    "pharma": ["pharma", "pharmaceutical"],
    "medical": ["medical device"],
    "food": ["rice export", "food export", "agri export"],
    "gold": ["gold import", "gold"],
    "steel": ["steel import", "steel"],
    "trade_deficit": ["trade deficit"],
    "foxconn": ["foxconn"],
    "hyundai": ["hyundai"],
    "tata": ["tata electronics"],
    "sipcot": ["sipcot"],
    "tidel": ["tidel park"],
    "voc_port": ["voc port", "v o chidambaranar"],
    "andaman": ["andaman", "nicobar", "port blair"],
    "puducherry": ["puducherry", "pondicherry"],
}
MEPZ_PRIORITY_KEYWORDS = [
    # Tamil Nadu industrial investment
    "tamil nadu", "chennai", "sriperumbudur", "oragadam", "hosur",
    "coimbatore", "tiruppur", "thoothukudi", "tuticorin", "sipcot",
    "tidel park", "foxconn", "hyundai", "yamaha", "tata electronics",

    # SEZ / customs / export compliance
    "sez", "special economic zone", "customs", "scomet", "cepa",
    "rules of origin", "dgft", "customs duty", "fta", "bis", "qco",

    # Trade and economy
    "rupee", "trade deficit", "gold import", "steel import",
    "rice export", "textile export", "fta talks",

    # Logistics and ports
    "voc port", "v o chidambaranar", "mundra", "container terminal",
    "cargo", "shipping", "warehouse", "supply chain", "logistics",

    # Manufacturing and high-tech
    "semiconductor", "electronics", "solar", "iphone", "data centre",
    "data center", "ev", "medical devices", "defence", "aerospace",

    # TAP region
    "puducherry", "pondicherry", "andaman", "nicobar", "port blair",
]

SOFT_EXCLUDE_KEYWORDS = [
    "election", "campaign", "party politics", "bjp", "congress", "mla", "mp",
    "temple", "mosque", "church", "religion", "protest", "stock",
    "company bags order", "contract", "stock exchange",
    "market opens", "market closes", "investors",
]

CATEGORY_ORDER = [
    "ðŸ“Š TRADE UPDATES",
    "ðŸšš LOGISTICS & INDUSTRIAL",
    "ðŸ­ MANUFACTURING & INDUSTRY",
    "ðŸ“œ POLICY & COMPLIANCE",
    "ðŸ’° ECONOMY & FINANCE",
    "ðŸ“Š SEZ UPDATES",
    "ðŸŒ GLOBAL & EMERGING TRADE",
]

EXCEL_HEADERS = [
    "Timestamp", "Category", "Title", "Link", "Published", "Source",
    "Insight_Heading", "Insight_Text", "Trade_Economic_Impact",
    "SEZ_Industrial_Relevance", "TAP_Region_Relevance", "Hashtags",
    "Full_Summary", "Fingerprint", "Gemini_Used", "Gemini_Model",
]


@dataclass(frozen=True)
class RawArticle:
    title: str
    link: str
    published: Optional[datetime]
    source: str
    description: str = ""


@dataclass(frozen=True)
class SummaryParts:
    insight_heading: str
    insight_text: str
    trade_impact: str
    sez_relevance: str
    tap_relevance: str
    hashtags: str
    gemini_used: bool
    gemini_model: str = ""


@dataclass(frozen=True)
class NewsItem:
    category: str
    title: str
    link: str
    published: Optional[datetime]
    source: str
    insight_heading: str
    insight_text: str
    trade_impact: str
    sez_relevance: str
    tap_relevance: str
    hashtags: str
    fingerprint: str
    gemini_used: bool
    gemini_model: str = ""

    def plain_block(self, index: int = 1) -> str:
        source_line = f"ðŸ—žï¸ Source: {self.source}" if self.source else "ðŸ—žï¸ Source: News Feed"
        published_line = ""
        if self.published:
            published_line = f"ðŸ•’ Published: {self.published.strftime('%d-%m-%Y %H:%M')}"

        return (
            f"**{index}. {self.title}**\n\n"
            f"{source_line}\n"
            f"{published_line}\n\n"
            f"ðŸ·ï¸ {self.hashtags}\n\n"
            f"ðŸš€ **{self.insight_heading}**\n"
            f"{self.insight_text}\n\n"
            f"ðŸ“Š **Trade / Economic Impact**\n"
            f"{self.trade_impact}\n\n"
            f"ðŸ­ **SEZ / Industrial Relevance**\n"
            f"{self.sez_relevance}\n\n"
            f"ðŸŒ **TAP Region/Relevance**\n"
            f"{self.tap_relevance}\n\n"
            # f"ðŸ”— {self.link}"
            f"ðŸ”— Source Link: {self.link}"
        )

def now_local() -> datetime:
    return datetime.now()


def today_key() -> str:
    return now_local().strftime("%Y-%m-%d")


def ensure_output_dir() -> Path:
    path = Path(OUTPUT_DIR)
    path.mkdir(parents=True, exist_ok=True)
    return path


def normalize_space(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def clean_html_text(value: str) -> str:
    if not value:
        return ""
    value = re.sub(r"<[^>]+>", " ", value)
    value = html.unescape(value)
    return normalize_space(value)


def clean_title(title: str) -> str:
    title = clean_html_text(title)
    title = re.sub(r"\s+-\s+[^-]{2,90}$", "", title).strip()
    title = re.sub(r"\s+\|\s+.*$", "", title).strip()
    return title


def title_key(title: str) -> str:
    title = clean_title(title).lower()
    title = re.sub(r"[^a-z0-9\s]", " ", title)
    title = re.sub(r"\s+", " ", title).strip()
    return title[:160]


def get_domain(link: str) -> str:
    try:
        return urllib.parse.urlparse(link).netloc.lower().replace("www.", "")
    except Exception:
        return ""


def make_fingerprint(title: str, link: str) -> str:
    clean = title_key(title)
    clean = re.sub(r"[^a-z0-9\s]", " ", clean.lower())
    clean = re.sub(r"\s+", " ", clean).strip()
    raw = clean
    return hashlib.sha256(raw.encode("utf-8", errors="ignore")).hexdigest()[:24]


def parse_datetime(value: str) -> Optional[datetime]:
    value = normalize_space(value)
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo:
            dt = dt.astimezone().replace(tzinfo=None)
        return dt
    except Exception:
        return None


def fix_google_news_link(link: str) -> str:
    if not link:
        return ""

    link = html.unescape(link.strip())

    parsed = urllib.parse.urlparse(link)
    query = urllib.parse.parse_qs(parsed.query)

    if "url" in query and query["url"]:
        return urllib.parse.unquote(query["url"][0])

    return link

def resolve_final_article_link(link: str) -> str:
    if not link:
        return ""

    link = html.unescape(link.strip())

    if "news.google.com" not in link:
        return link

    try:
        result = gnewsdecoder(link, interval=1)

        if isinstance(result, dict):
            decoded_url = result.get("decoded_url", "")

            if decoded_url and decoded_url.startswith("http"):
                return decoded_url

    except Exception as exc:
        print("Google News decode failed:", exc)

    return ""

def truncate_text(text: str, max_chars: int) -> str:
    text = normalize_space(text)
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3].rstrip() + "..."


def contains_any(text: str, keywords: Iterable[str]) -> bool:
    text = text.lower()
    return any(k.lower() in text for k in keywords)


def is_placeholder(value: str) -> bool:
    return not value or value.startswith("PASTE_YOUR_")


def get_greeting() -> str:
    hour = now_local().hour
    if hour < 12:
        return "ðŸŒ… Good Morning ðŸ‘‹"
    if hour < 17:
        return "â˜€ï¸ Good Afternoon ðŸ‘‹"
    if hour < 21:
        return "ðŸŒ™ Good Evening ðŸ‘‹"
    return "ðŸŒ™ Good Night ðŸ‘‹"


def safe_webhook_display() -> str:
    if not TEAMS_WEBHOOK_URL:
        return "EMPTY"
    if len(TEAMS_WEBHOOK_URL) < 20:
        return TEAMS_WEBHOOK_URL
    return TEAMS_WEBHOOK_URL[:45] + "..." + TEAMS_WEBHOOK_URL[-10:]


def state_path(name: str) -> Path:
    return ensure_output_dir() / name


def load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def history_file() -> Path:
    return state_path("sent_history.json")


def daily_usage_file() -> Path:
    return state_path(f"daily_usage_{today_key()}.json")


def summary_cache_file() -> Path:
    return state_path(f"summary_cache_{today_key()}.json")


def load_sent_history() -> Dict[str, Dict]:
    data = load_json(history_file(), {})
    if not isinstance(data, dict):
        return {}

    cutoff = now_local() - timedelta(days=DUPLICATE_HISTORY_DAYS)
    cleaned = {}

    for fingerprint, item in data.items():
        try:
            sent_at = datetime.fromisoformat(item.get("sent_at", ""))
        except Exception:
            continue
        if sent_at >= cutoff:
            cleaned[fingerprint] = item

    if cleaned != data:
        save_json(history_file(), cleaned)

    return cleaned


def save_sent_history(history: Dict[str, Dict]) -> None:
    save_json(history_file(), history)


def load_daily_usage() -> Dict:
    data = load_json(
        daily_usage_file(),
        {"date": today_key(), "gemini_summaries": 0, "news_sent": 0, "slots_sent": {}},
    )

    if data.get("date") != today_key():
        data = {"date": today_key(), "gemini_summaries": 0, "news_sent": 0, "slots_sent": {}}

    data.setdefault("gemini_summaries", 0)
    data.setdefault("news_sent", 0)
    data.setdefault("slots_sent", {})
    return data


def save_daily_usage(usage: Dict) -> None:
    save_json(daily_usage_file(), usage)


def load_summary_cache() -> Dict[str, Dict]:
    data = load_json(summary_cache_file(), {})
    return data if isinstance(data, dict) else {}


def save_summary_cache(cache: Dict[str, Dict]) -> None:
    save_json(summary_cache_file(), cache)


def time_to_minutes(value: str) -> int:
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


def current_minutes() -> int:
    current = now_local()
    return current.hour * 60 + current.minute


def get_due_news_slots(usage: Dict) -> List[Dict]:
    return [
        {
            "id": f"regular_run_{now_local().strftime('%H%M%S')}",
            "label": "ðŸ“° Trade Intelligence Update",
            "start": "00:00",
            "cutoff": "23:59",
            "limit": MAX_NEWS_PER_RUN,
        }
    ]


def mark_slot_sent(usage: Dict, slot: Dict, sent_count: int) -> None:
    usage.setdefault("slots_sent", {})
    usage["slots_sent"][slot["id"]] = {
        "label": slot["label"],
        "sent_at": now_local().isoformat(timespec="seconds"),
        "news_count": sent_count,
    }
    save_daily_usage(usage)


def setup_excel() -> None:
    excel_path = Path(EXCEL_FILE)
    excel_path.parent.mkdir(parents=True, exist_ok=True)

    if not excel_path.exists():
        wb = Workbook()
        ws = wb.active
        ws.title = "Trade Intelligence"
        ws.append(EXCEL_HEADERS)
        wb.save(excel_path)
        return

    wb = load_workbook(excel_path)
    ws = wb.active

    if ws.max_row < 1 or ws.cell(row=1, column=1).value is None:
        ws.append(EXCEL_HEADERS)
        wb.save(excel_path)
        return

    headers = [ws.cell(row=1, column=i).value for i in range(1, ws.max_column + 1)]
    changed = False
    for header in EXCEL_HEADERS:
        if header not in headers:
            ws.cell(row=1, column=ws.max_column + 1).value = header
            headers.append(header)
            changed = True
    if changed:
        wb.save(excel_path)


def append_items_to_excel(items: List[NewsItem]) -> None:
    if not items:
        return

    setup_excel()
    wb = load_workbook(EXCEL_FILE)
    ws = wb.active
    headers = [ws.cell(row=1, column=i).value for i in range(1, ws.max_column + 1)]
    header_index = {name: idx + 1 for idx, name in enumerate(headers)}

    for item in items:
        values = {
            "Timestamp": now_local().strftime("%Y-%m-%d %H:%M:%S"),
            "Category": item.category,
            "Title": item.title,
            "Link": item.link,
            "Published": item.published.strftime("%Y-%m-%d %H:%M:%S") if item.published else "",
            "Source": item.source,
            "Insight_Heading": item.insight_heading,
            "Insight_Text": item.insight_text,
            "Trade_Economic_Impact": item.trade_impact,
            "SEZ_Industrial_Relevance": item.sez_relevance,
            "TAP_Region_Relevance": item.tap_relevance,
            "Hashtags": item.hashtags,
            "Full_Summary": item.plain_block(),
            "Fingerprint": item.fingerprint,
            "Gemini_Used": "Yes" if item.gemini_used else "No",
            "Gemini_Model": item.gemini_model,
        }

        row = [None] * len(headers)
        for key, value in values.items():
            if key in header_index:
                row[header_index[key] - 1] = value
        ws.append(row)

    wb.save(EXCEL_FILE)


def fetch_url(url: str) -> Optional[bytes]:
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/rss+xml, application/xml, text/xml, /",
        "Accept-Language": "en-IN,en;q=0.9",
    }

    for attempt in range(1, 4):
        try:
            response = requests.get(url, headers=headers, timeout=20)
            if response.status_code == 200 and response.content:
                return response.content
            print(f"Feed status {response.status_code}: {url}")
        except requests.RequestException as exc:
            print(f"Feed request failed attempt {attempt}/3: {exc}")
        time.sleep(1.2)

    return None


def parse_feed(content: bytes, feed_url: str) -> List[RawArticle]:
    articles: List[RawArticle] = []

    if feedparser is None:
        print("feedparser package missing. Install with: pip install feedparser")
        return articles

    parsed = feedparser.parse(content)
    if parsed.bozo:
        print(f"Feed warning, continuing safely: {feed_url}")

    feed_source = get_domain(feed_url)

    for entry in parsed.entries:
        title = clean_title(entry.get("title", ""))
        link = fix_google_news_link(entry.get("link", ""))
        published_raw = entry.get("published", "") or entry.get("updated", "")
        published = parse_datetime(published_raw) if published_raw else None
        description = clean_html_text(entry.get("summary", "") or entry.get("description", ""))

        source = ""
        try:
            source_obj = entry.get("source", {})
            if isinstance(source_obj, dict):
                source = source_obj.get("title", "")
        except Exception:
            source = ""

        if not source:
            source = feed_source or get_domain(link)

        if not title or not link.startswith("http"):
            continue

        articles.append(RawArticle(title, link, published, source, description))

    return articles


def collect_raw_articles() -> List[RawArticle]:
    articles: List[RawArticle] = []

    for feed_url in RSS_FEEDS:
        content = fetch_url(feed_url)
        if not content:
            continue
        articles.extend(parse_feed(content, feed_url)[:25])
        time.sleep(0.4)

    return articles


def article_age_hours(article: RawArticle) -> Optional[float]:
    if not article.published:
        return None
    age = now_local() - article.published
    return age.total_seconds() / 3600


def is_fresh_article(article: RawArticle) -> bool:
    age = article_age_hours(article)
    if age is None:
        return False
    if age < -2:
        return False
    return age <= MAX_ARTICLE_AGE_HOURS

def relevance_score(article: RawArticle) -> int:
    text = f"{article.title} {article.description}".lower()
    score = 0

    # Priority 1: Direct MEPZ / SEZ / government trade compliance
    priority_1 = [
        "mepz", "sez", "special economic zone", "export zone",
        "customs", "dgft", "scomet", "duty", "tariff",
        "rules of origin", "qco", "bis", "compliance",
    ]

    # Priority 2: Tamil Nadu region
    priority_2 = [
        "tamil nadu", "chennai", "sriperumbudur", "oragadam",
        "hosur", "coimbatore", "tiruppur", "thoothukudi",
        "tuticorin", "voc port", "v o chidambaranar",
        "ennore", "kattupalli", "sipcot", "tidel",
    ]

    # Priority 3: TAP region
    priority_3 = [
        "puducherry", "pondicherry", "andaman", "nicobar",
        "port blair",
    ]

    # Priority 4: Core trade
    priority_4 = [
        "export", "exports", "import", "imports",
        "fta", "free trade agreement", "trade agreement",
        "trade deal", "trade pact", "cepa", "ceca",
        "market access", "trade deficit",
    ]

    # Priority 5: Logistics
    priority_5 = [
        "logistics", "shipping", "port", "cargo", "container",
        "freight", "warehouse", "warehousing", "supply chain",
        "corridor", "gati shakti",
    ]

    # Priority 6: Industries important for MEPZ/TAP
    priority_6 = [
        "manufacturing", "industrial", "electronics",
        "semiconductor", "chip", "textile", "garment",
        "pharma", "pharmaceutical", "medical device",
        "automobile", "ev", "electric vehicle",
        "defence", "aerospace", "renewable", "solar",
        "green hydrogen", "jewellery", "jewelry",
    ]

    # Priority 7: Economy
    priority_7 = [
        "rupee", "dollar", "forex", "oil", "crude",
        "gold", "inflation", "commodity",
    ]

    for keyword in priority_1:
        if keyword in text:
            score += 12

    for keyword in priority_2:
        if keyword in text:
            score += 10

    for keyword in priority_3:
        if keyword in text:
            score += 9

    for keyword in priority_4:
        if keyword in text:
            score += 7

    for keyword in priority_5:
        if keyword in text:
            score += 5

    for keyword in priority_6:
        if keyword in text:
            score += 4

    for keyword in priority_7:
        if keyword in text:
            score += 2

    for keyword in EXCLUDE_KEYWORDS:
        if keyword in text:
            score -= 20

    for keyword in SOFT_EXCLUDE_KEYWORDS:
        if keyword in text:
            score -= 5

    trusted = [
        "pib.gov",
        "dgft.gov",
        "commerce.gov",
        "sezindia",
        "mepz",
        "thehindubusinessline",
        "economictimes",
        "financialexpress",
        "business-standard",
        "livemint",
        "reuters",
    ]

    domain = get_domain(article.link)

    if any(x in domain for x in trusted):
        score += 3

    return score


def is_relevant(article: RawArticle) -> bool:
    text = f"{article.title} {article.description}".lower()
    if not is_fresh_article(article):
        return False
    if contains_any(text, EXCLUDE_KEYWORDS):
        return False
    return relevance_score(article) >= 3

def make_local_event_key(title: str, description: str = "") -> str:
    text = f"{title} {description}".lower()
    text = clean_title(text)
    text = re.sub(r"[^a-z0-9\s]", " ", text)

    remove_words = {
        "india", "indian", "govt", "government", "ministry", "finance",
        "news", "update", "report", "reports", "says", "said", "latest",
        "today", "new", "major", "big", "may", "likely", "could", "will",
        "the", "and", "for", "with", "from", "that", "this", "into",
        "over", "under", "between", "about", "against", "what", "why",
        "how", "after", "before",
    }

    words = re.findall(r"[a-z0-9]{4,}", text)
    useful_words = []

    for word in words:
        if word not in remove_words:
            useful_words.append(word)

    useful_words = sorted(set(useful_words))
    return " ".join(useful_words[:18])


def gemini_event_key(article: RawArticle) -> str:
    local_key = make_local_event_key(article.title, article.description)

    if is_placeholder(GEMINI_API_KEY):
        return local_key

    prompt = f"""
You are creating a duplicate-detection event key for a government trade news bot.

Read this news headline and description.

Headline:
{article.title}

Description:
{article.description}

Create ONE short event key that represents the real underlying news event.

Rules:
- Same event from different sources must produce the SAME key.
- Ignore source name, journalist style, and extra words.
- Do not include dates unless date is essential to the event.
- Do not include website/source name.
- Keep only the core event meaning.
- Use simple lowercase English words.
- Maximum 12 words.
- Reply only the event key, nothing else.

Examples:
Headline: Govt waives customs duty on nuclear power equipment imports
Event key: customs duty waived on nuclear power equipment imports

Headline: Finance ministry regularises duty exemption on nuclear power imports
Event key: customs duty waived on nuclear power equipment imports

Headline: Electronics pharma engineering goods lead Indias FTA dividend
Event key: fta boosts electronics pharma engineering exports

Headline: Indias export winners under FTAs electronics engineering pharma
Event key: fta boosts electronics pharma engineering exports

Headline: US Iran peace deal rupee perks up
Event key: us iran peace news strengthens rupee
"""

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0,
            "maxOutputTokens": 40,
        },
    }

    for model in GEMINI_MODEL_CANDIDATES:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"

        try:
            response = requests.post(url, json=payload, timeout=20)

            if response.status_code != 200:
                continue

            result = response.json()
            candidates = result.get("candidates", [])

            if not candidates:
                continue

            parts = candidates[0].get("content", {}).get("parts", [])
            answer = " ".join(p.get("text", "") for p in parts)
            answer = answer.lower().strip()
            answer = re.sub(r"[^a-z0-9\s]", " ", answer)
            answer = re.sub(r"\s+", " ", answer).strip()

            if answer:
                return answer[:160]

        except Exception as exc:
            print(f"Gemini event key error: {exc}")
            break

    return local_key


def dedupe_articles(
    raw_articles: List[RawArticle],
    history: Dict[str, Dict]
) -> List[RawArticle]:

    selected = []

    seen_fingerprints = set()
    used_topics = set()

    sorted_articles = sorted(
        raw_articles,
        key=lambda a: (
            relevance_score(a),
            a.published.timestamp()
            if a.published else 0,
        ),
        reverse=True,
    )

    for article in sorted_articles:

        if not is_relevant(article):
            continue

        fingerprint = make_fingerprint(
            article.title,
            article.link,
        )

        if fingerprint in history:
            continue

        if fingerprint in seen_fingerprints:
            continue

        topic = detect_topic(article)

        if topic in used_topics:
            print(
                f"Topic already used: "
                f"{topic}"
            )
            continue

        selected.append(article)

        seen_fingerprints.add(
            fingerprint
        )

        used_topics.add(
            topic
        )

        if len(selected) >= 30:
            break

    return selected

def local_strict_similarity(title1: str, title2: str) -> bool:
    t1 = title_key(title1)
    t2 = title_key(title2)

    if not t1 or not t2:
        return False

    words1 = set(re.findall(r"[a-z0-9]{4,}", t1))
    words2 = set(re.findall(r"[a-z0-9]{4,}", t2))

    if not words1 or not words2:
        return False

    common = words1 & words2
    union = words1 | words2

    word_score = len(common) / max(len(union), 1)
    text_score = difflib.SequenceMatcher(None, t1, t2).ratio()

    if word_score >= 0.30:
        return True

    if text_score >= 0.65:
        return True

    return False

def duplicate_event_key(article: RawArticle) -> str:
    text = f"{article.title} {article.description}".lower()
    text = re.sub(r"[^a-z0-9%\$â‚¹.\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    important_numbers = re.findall(
        r"\d+(?:\.\d+)?\s*(?:%|billion|crore|lakh|mn|million|bn)?",
        text,
    )

    event_words = []

    groups = {
        "exports": ["export", "exports", "shipment", "shipments"],
        "imports": ["import", "imports"],
        "trade_deficit": ["trade deficit", "deficit widens", "deficit narrows"],
        "fta": ["fta", "free trade agreement", "trade deal", "trade pact"],
        "india_eu": ["india eu", "india-eu", "european union"],
        "slovakia": ["slovakia", "slovak"],
        "rupee": ["rupee", "dollar", "forex"],
        "gold": ["gold", "jewellery", "jewelry"],
        "oil": ["oil", "crude", "brent"],
        "semiconductor": ["semiconductor", "chip", "memory"],
        "logistics": ["logistics", "shipping", "cargo", "port", "container"],
        "customs": ["customs", "duty", "tariff"],
        "tamil_nadu": ["tamil nadu", "chennai", "thoothukudi", "puducherry"],
    }

    for key, words in groups.items():
        if any(word in text for word in words):
            event_words.append(key)

    month_words = [
        "january", "february", "march", "april", "may", "june",
        "july", "august", "september", "october", "november", "december",
    ]

    for month in month_words:
        if month in text:
            event_words.append(month)

    clean_title_words = re.findall(r"[a-z0-9]{4,}", title_key(article.title))

    stop_words = {
        "india", "indian", "news", "report", "reports", "says", "said",
        "amid", "after", "before", "with", "from", "into", "over",
        "this", "that", "will", "could", "major", "latest", "update",
    }

    useful_words = [
        word for word in clean_title_words
        if word not in stop_words
    ]

    event_words.extend(useful_words[:8])

    numbers_part = " ".join(important_numbers[:4])
    words_part = " ".join(sorted(set(event_words)))

    return f"{words_part} {numbers_part}".strip()


def is_duplicate_event(
    article: RawArticle,
    selected_articles: List[RawArticle],
    history: Dict[str, Dict],
) -> bool:
    current_event_key = duplicate_event_key(article)

    for old_article in selected_articles:
        old_event_key = duplicate_event_key(old_article)
        ratio = difflib.SequenceMatcher(
            None,
            current_event_key,
            old_event_key,
        ).ratio()

        if ratio >= 0.72:
            print("Duplicate event skipped from current run:", article.title)
            return True

    for item in history.values():
        old_title = item.get("title", "")
        old_event_key = item.get("event_key", "")

        if not old_event_key and old_title:
            dummy_article = RawArticle(
                title=old_title,
                link=item.get("link", ""),
                published=None,
                source="",
                description="",
            )
            old_event_key = duplicate_event_key(dummy_article)

        if old_event_key:
            ratio = difflib.SequenceMatcher(
                None,
                current_event_key,
                old_event_key,
            ).ratio()

            if ratio >= 0.72:
                print("Duplicate event skipped from old history:", article.title)
                return True

    return False


def dedupe_articles(raw_articles: List[RawArticle], history: Dict[str, Dict]) -> List[RawArticle]:
    selected: List[RawArticle] = []
    seen_fingerprints: Set[str] = set()
    seen_titles: List[str] = []

    history_titles = [
        item.get("title", "")
        for item in history.values()
        if item.get("title")
    ]

    sorted_articles = sorted(
        raw_articles,
        key=lambda a: (
            relevance_score(a),
            a.published.timestamp() if a.published else 0,
        ),
        reverse=True,
    )

    for article in sorted_articles:
        if not is_relevant(article):
            continue

        fingerprint = make_fingerprint(article.title, article.link)

        if fingerprint in history:
            continue

        if fingerprint in seen_fingerprints:
            continue

        if is_duplicate_news_strict(article, selected, history):
            continue

        if is_duplicate_event(article, selected, history):
            continue

        selected.append(article)
        seen_fingerprints.add(fingerprint)
        seen_titles.append(article.title)

    return selected

def is_title_similar(title: str, previous_titles: Iterable[str], threshold: float = 0.88) -> bool:
    for old in previous_titles:
        if local_strict_similarity(title, old):
            return True

        ratio = difflib.SequenceMatcher(
            None,
            title_key(title),
            title_key(old),
        ).ratio()

        if ratio >= threshold:
            return True

    return False

def is_duplicate_news_strict(article: RawArticle, selected_articles: List[RawArticle], history: Dict[str, Dict]) -> bool:
    current_title = article.title

    for old_article in selected_articles:
        if is_title_similar(current_title, [old_article.title]):
            print("Duplicate skipped from current run:", article.title)
            return True

    history_titles = [
        item.get("title", "")
        for item in history.values()
        if item.get("title")
    ]

    if is_title_similar(current_title, history_titles):
        print("Duplicate skipped from old history:", article.title)
        return True

    return False

def get_category(title: str, description: str = "") -> str:
    text = f"{title} {description}".lower()

    if any(k in text for k in ["sez", "special economic zone", "export zone"]):
        return "ðŸ“Š SEZ UPDATES"
    if any(k in text for k in ["logistics", "freight", "shipping", "port", "cargo", "container", "warehouse", "warehousing", "corridor", "gati shakti", "supply chain"]):
        return "ðŸšš LOGISTICS & INDUSTRIAL"
    if any(k in text for k in ["manufacturing", "factory", "industrial", "cluster", "industrial park", "pli", "electronics", "semiconductor", "textile", "gems", "jewellery", "jewelry", "pharma", "automobile"]):
        return "ðŸ­ MANUFACTURING & INDUSTRY"
    if any(k in text for k in ["customs", "duty", "tariff", "anti-dumping", "qco", "bis", "compliance", "notification", "policy", "scheme", "licensing", "restriction", "regulation"]):
        return "ðŸ“œ POLICY & COMPLIANCE"
    if any(k in text for k in ["fdi", "foreign investment", "investment", "forex", "rupee", "dollar", "gold", "oil", "commodity", "inflation", "credit", "finance", "bank"]):
        return "ðŸ’° ECONOMY & FINANCE"
    if any(k in text for k in ["fta", "cepa", "ceca", "trade agreement", "trade deal", "bilateral", "export", "import", "trade deficit", "shipment", "market access"]):
        return "ðŸ“Š TRADE UPDATES"

    return "ðŸŒ GLOBAL & EMERGING TRADE"


def sector_from_text(text: str) -> str:
    t = text.lower()
    mapping = [
        ("gold", "gold and precious metals"),
        ("jewellery", "gems and jewellery"),
        ("jewelry", "gems and jewellery"),
        ("electronics", "electronics manufacturing"),
        ("semiconductor", "semiconductor ecosystem"),
        ("textile", "textiles and garments"),
        ("pharma", "pharmaceuticals"),
        ("port", "port-led logistics"),
        ("shipping", "shipping and cargo movement"),
        ("freight", "freight movement"),
        ("warehouse", "warehousing"),
        ("customs", "customs compliance"),
        ("duty", "duty and tariff planning"),
        ("tariff", "tariff planning"),
        ("fdi", "foreign investment"),
        ("rupee", "currency-sensitive trade"),
        ("dollar", "currency-sensitive trade"),
        ("oil", "energy imports"),
        ("green hydrogen", "green hydrogen"),
        ("digital", "digital trade"),
        ("e-commerce", "e-commerce"),
        ("fta", "preferential trade"),
        ("export", "export trade"),
        ("import", "import trade"),
        ("sez", "SEZ operations"),
    ]
    for key, value in mapping:
        if key in t:
            return value
    return "trade and industrial activity"


def fallback_hashtags(article: RawArticle, category: str) -> str:
    text = f"{article.title} {article.description} {category}".lower()
    tags = ["#TradeIntelligence", "#MEPZ", "#SEZ"]

    if "tamil" in text or "chennai" in text or "thoothukudi" in text or "tuticorin" in text:
        tags.append("#TamilNadu")
    if "andaman" in text or "nicobar" in text or "port blair" in text:
        tags.append("#AndamanNicobar")
    if "pondicherry" in text or "puducherry" in text:
        tags.append("#Puducherry")
    if "export" in text:
        tags.append("#Exports")
    if "import" in text:
        tags.append("#Imports")
    if "logistics" in text or "port" in text or "shipping" in text:
        tags.append("#Logistics")
    if "manufacturing" in text or "industrial" in text:
        tags.append("#Manufacturing")
    if "gold" in text or "rupee" in text or "dollar" in text or "oil" in text:
        tags.append("#Economy")

    return " ".join(dict.fromkeys(tags[:7]))


def fallback_summary(article: RawArticle, category: str) -> SummaryParts:
    text = f"{article.title} {article.description}".lower()
    sector = sector_from_text(text)

    heading = "Key Trade Update"
    insight = f"This news is important for {sector}. It may affect business planning, trade movement, or industrial activity."
    impact = "This may affect costs, supply chains, exports, imports, pricing, or business confidence. Companies should watch the development and plan accordingly."
    sez = "SEZ units should check whether this affects raw material cost, export demand, logistics, compliance, or future investment decisions."
    tap = "For the TAP region, this matters because Tamil Nadu, Andaman & Nicobar, and Puducherry depend on trade, ports, manufacturing, logistics, tourism, and export-linked activity."

    return SummaryParts(
        insight_heading=heading,
        insight_text=insight,
        trade_impact=impact,
        sez_relevance=sez,
        tap_relevance=tap,
        hashtags=fallback_hashtags(article, category),
        gemini_used=False,
        gemini_model="fallback",
    )


def extract_json_from_text(text: str) -> Optional[Dict]:
    if not text:
        return None

    text = text.strip()
    if text.startswith(""):
        text = re.sub(r"^(?:json)?", "", text, flags=re.IGNORECASE).strip()
        text = re.sub(r"$", "", text).strip()

    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except Exception:
        pass

    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, dict):
                return data
        except Exception:
            return None

    return None


def clean_summary_part(value: str, max_chars: int) -> str:
    value = clean_html_text(value)
    value = value.replace("**", "").strip()
    return truncate_text(value, max_chars)


def gemini_available(usage: Dict) -> bool:
    if is_placeholder(GEMINI_API_KEY):
        return False
    return usage.get("gemini_summaries", 0) < MAX_GEMINI_SUMMARIES_PER_DAY


def extract_json_from_text(text: str) -> Optional[Dict]:
    if not text:
        return None

    text = text.strip()

    if text.startswith(""):
        text = re.sub(r"^(?:json)?", "", text, flags=re.IGNORECASE).strip()
        text = re.sub(r"$", "", text).strip()

    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except Exception:
        pass

    match = re.search(r"\{.*\}", text, flags=re.DOTALL)

    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, dict):
                return data
        except Exception:
            return None

    return None


def clean_summary_part(value: str, max_chars: int) -> str:
    value = clean_html_text(value)
    value = value.replace("**", "").strip()
    return truncate_text(value, max_chars)


def gemini_available(usage: Dict) -> bool:
    if is_placeholder(GEMINI_API_KEY):
        return False

    return usage.get("gemini_summaries", 0) < MAX_GEMINI_SUMMARIES_PER_DAY


def call_gemini_for_summary(article: RawArticle, category: str, usage: Dict) -> Optional[SummaryParts]:
    if not gemini_available(usage):
        return None

    prompt = f"""
IMPORTANT SUMMARY STYLE: Write the main news summary in 2 to 3 crisp sentences, around 45 to 75 words. Do not write a single-line summary. Use formal official language. Focus on what happened, why it matters, and the trade/SEZ relevance.\n\n
You are preparing a simple and attractive Trade Intelligence Update for MEPZ-SEZ officers and general readers.

Write in simple English that a layman can understand.
Avoid difficult words and avoid repeated phrases.
Do not invent exact numbers unless they are in the title or description.
Make each news summary unique, clear, and useful.

TAP means Tamil Nadu, Andaman & Nicobar, and Puducherry. MEPZ-SEZ works for this TAP region.

News category: {category}
Title: {article.title}
Source: {article.source}
Description: {article.description}
Link: {article.link}

Return ONLY valid JSON with these 6 fields:
{{
  "insight_heading": "short attractive heading, maximum 8 words, no markdown",
  "insight_text": "2 simple sentences maximum, easy for a layman to understand",
  "trade_impact": "2 simple sentences maximum, explain trade/economic impact in plain language",
  "sez_relevance": "2 simple sentences maximum, explain SEZ/industrial relevance clearly",
  "tap_relevance": "2 simple sentences maximum, explain relevance for Tamil Nadu, Andaman & Nicobar, and Puducherry under MEPZ-SEZ",
  "hashtags": "5 to 7 relevant hashtags separated by spaces"
}}
"""

    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": prompt
                    }
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.65,
            "topP": 0.95,
            "maxOutputTokens": 850,
        },
    }

    result = None
    working_model = ""

    for model in GEMINI_MODEL_CANDIDATES:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={GEMINI_API_KEY}"
        )

        try:
            response = requests.post(url, json=payload, timeout=35)

            if response.status_code == 200:
                result = response.json()
                working_model = model
                print(f"âœ… Gemini working model: {model}")
                break

            print(f"âš ï¸ Gemini model failed: {model} | Status: {response.status_code}")

            if response.status_code == 404:
                continue

            if response.status_code == 429:
                print("âš ï¸ Gemini quota reached. Using fallback summary.")
                return None

        except requests.RequestException as exc:
            print(f"Gemini request error with {model}: {exc}")

    if result is None:
        print("âŒ All Gemini Flash models failed. Using fallback summary.")
        return None

    candidates = result.get("candidates", [])

    if not candidates:
        return None

    parts = candidates[0].get("content", {}).get("parts", [])
    text = "\n".join(p.get("text", "") for p in parts)
    data = extract_json_from_text(text)

    if not data:
        print("Gemini returned non-JSON summary. Using fallback.")
        return None

    insight_heading = clean_summary_part(data.get("insight_heading", ""), 90)
    insight_text = clean_summary_part(data.get("insight_text", ""), 480)
    trade_impact = clean_summary_part(data.get("trade_impact", ""), 480)
    sez_relevance = clean_summary_part(data.get("sez_relevance", ""), 480)
    tap_relevance = clean_summary_part(data.get("tap_relevance", ""), 480)
    hashtags = clean_summary_part(data.get("hashtags", ""), 180)

    if not hashtags:
        hashtags = fallback_hashtags(article, category)

    if not all([insight_heading, insight_text, trade_impact, sez_relevance, tap_relevance]):
        return None

    usage["gemini_summaries"] = usage.get("gemini_summaries", 0) + 1
    save_daily_usage(usage)

    return SummaryParts(
        insight_heading=insight_heading,
        insight_text=insight_text,
        trade_impact=trade_impact,
        sez_relevance=sez_relevance,
        tap_relevance=tap_relevance,
        hashtags=hashtags,
        gemini_used=True,
        gemini_model=working_model,
    )

def get_summary_for_article(article: RawArticle, category: str, usage: Dict, cache: Dict[str, Dict]) -> Optional[SummaryParts]:
    fingerprint = make_fingerprint(article.title, article.link)

    if fingerprint in cache:
        cached = cache[fingerprint]

        if cached.get("gemini_used") and cached.get("tap_relevance") and cached.get("hashtags"):
            return SummaryParts(
                insight_heading=cached.get("insight_heading", ""),
                insight_text=cached.get("insight_text", ""),
                trade_impact=cached.get("trade_impact", ""),
                sez_relevance=cached.get("sez_relevance", ""),
                tap_relevance=cached.get("tap_relevance", ""),
                hashtags=cached.get("hashtags", ""),
                gemini_used=True,
                gemini_model=cached.get("gemini_model", ""),
            )

    summary = call_gemini_for_summary(article, category, usage)

    if summary is None:
        print("Gemini summary not available. Skipping this news:", article.title)
        return None

    cache[fingerprint] = {
        "insight_heading": summary.insight_heading,
        "insight_text": summary.insight_text,
        "trade_impact": summary.trade_impact,
        "sez_relevance": summary.sez_relevance,
        "tap_relevance": summary.tap_relevance,
        "hashtags": summary.hashtags,
        "gemini_used": summary.gemini_used,
        "gemini_model": summary.gemini_model,
    }

    save_summary_cache(cache)
    return summary


def convert_article_to_item(article: RawArticle, usage: Dict, cache: Dict[str, Dict]) -> Optional[NewsItem]:
    final_link = resolve_final_article_link(article.link)

    print("DEBUG TITLE:", article.title)
    print("ORIGINAL LINK:", article.link)
    print("FINAL LINK:", final_link)

    if not final_link or "news.google.com" in final_link:
        print("Skipping before Gemini because source link is not usable:", article.title)
        return None

    article = RawArticle(
        title=article.title,
        link=final_link,
        published=article.published,
        source=article.source or get_domain(final_link),
        description=article.description,
    )

    category = get_category(article.title, article.description)
    summary = get_summary_for_article(article, category, usage, cache)

    if summary is None:
        return None

    fingerprint = make_fingerprint(article.title, article.link)

    return NewsItem(
        category=category,
        title=article.title,
        link=article.link,
        published=article.published,
        source=article.source or get_domain(article.link),
        insight_heading=summary.insight_heading,
        insight_text=summary.insight_text,
        trade_impact=summary.trade_impact,
        sez_relevance=summary.sez_relevance,
        tap_relevance=summary.tap_relevance,
        hashtags=summary.hashtags,
        fingerprint=fingerprint,
        gemini_used=summary.gemini_used,
        gemini_model=summary.gemini_model,
    )

def is_global_or_fta_news(article: RawArticle) -> bool:
    text = f"{article.title} {article.description}".lower()

    global_words = [
        "fta", "free trade agreement", "trade deal", "trade pact",
        "global", "world", "europe", "eu", "uk", "us", "usa",
        "china", "japan", "korea", "vietnam", "thailand",
        "middle east", "gulf", "west asia", "iran", "russia",
    ]

    return any(word in text for word in global_words)


def is_mepz_priority_news(article: RawArticle) -> bool:
    text = f"{article.title} {article.description}".lower()

    priority_words = [
        "mepz", "sez", "special economic zone",
        "export", "exports", "import", "imports",
        "customs", "duty", "tariff", "dgft",
        "tamil nadu", "chennai", "sriperumbudur", "oragadam",
        "hosur", "coimbatore", "tiruppur", "thoothukudi",
        "tuticorin", "voc port", "v o chidambaranar",
        "puducherry", "pondicherry", "andaman", "nicobar",
        "port", "cargo", "shipping", "logistics",
        "electronics", "semiconductor", "textile", "garment",
        "pharma", "medical device", "automobile", "ev",
        "defence", "aerospace", "manufacturing",
    ]

    return any(word in text for word in priority_words)

def priority_rank(article: RawArticle) -> int:
    text = f"{article.title} {article.description}".lower()

    # Priority 1: Direct MEPZ / SEZ / compliance news
    if any(k in text for k in [
        "mepz", "sez", "special economic zone", "export zone",
        "customs", "dgft", "scomet", "rules of origin",
        "qco", "bis", "compliance"
    ]):
        return 1

    # Priority 2: Tamil Nadu related news
    if any(k in text for k in [
        "tamil nadu", "chennai", "sriperumbudur", "oragadam",
        "hosur", "coimbatore", "tiruppur", "thoothukudi",
        "tuticorin", "voc port", "v o chidambaranar",
        "ennore", "kattupalli", "sipcot", "tidel"
    ]):
        return 2

    # Priority 3: Puducherry / Andaman / Nicobar
    if any(k in text for k in [
        "puducherry", "pondicherry", "andaman",
        "nicobar", "port blair"
    ]):
        return 3

    # Priority 4: Export / import / FTA
    if any(k in text for k in [
        "export", "exports", "import", "imports",
        "fta", "free trade agreement", "trade agreement",
        "trade deal", "trade pact", "cepa", "ceca",
        "market access", "trade deficit"
    ]):
        return 4

    # Priority 5: Logistics / port / cargo
    if any(k in text for k in [
        "logistics", "shipping", "port", "cargo",
        "container", "freight", "warehouse",
        "warehousing", "supply chain", "corridor"
    ]):
        return 5

    # Priority 6: Manufacturing sectors
    if any(k in text for k in [
        "manufacturing", "industrial", "electronics",
        "semiconductor", "chip", "pharma", "pharmaceutical",
        "textile", "garment", "automobile", "ev",
        "electric vehicle", "defence", "aerospace",
        "medical device", "solar", "renewable"
    ]):
        return 6

    # Priority 7: Economy
    if any(k in text for k in [
        "rupee", "dollar", "forex", "oil", "crude",
        "gold", "inflation", "commodity"
    ]):
        return 7

    # Priority 8: Global / general
    return 8


def select_news_items(
    raw_articles: List[RawArticle],
    history: Dict[str, Dict],
    usage: Dict,
    desired_limit: Optional[int] = None,
) -> List[NewsItem]:

    remaining_daily_quota = MAX_NEWS_PER_DAY - int(usage.get("news_sent", 0))

    if remaining_daily_quota <= 0:
        print(f"Daily news limit reached: {MAX_NEWS_PER_DAY}")
        return []

    max_this_run = remaining_daily_quota

    if desired_limit is not None:
        max_this_run = min(max_this_run, desired_limit)

    fresh_unique_articles = dedupe_articles(raw_articles, history)

    if not fresh_unique_articles:
        return []

    final_article_pool = sorted(
        fresh_unique_articles,
        key=lambda article: (
            priority_rank(article),
            -relevance_score(article),
            -(article.published.timestamp() if article.published else 0),
        ),
    )

    cache = load_summary_cache()
    selected: List[NewsItem] = []
    category_counts: Dict[str, int] = {}
    global_selected_count = 0

    for article in final_article_pool:
        if len(selected) >= max_this_run:
            break

        category = get_category(article.title, article.description)

        if category_counts.get(category, 0) >= MAX_NEWS_PER_CATEGORY:
            continue

        if is_global_or_fta_news(article) and not is_mepz_priority_news(article):
            if global_selected_count >= 5:
                continue

        item = convert_article_to_item(article, usage, cache)

        if item is None:
            continue

        selected.append(item)
        category_counts[category] = category_counts.get(category, 0) + 1

        if is_global_or_fta_news(article) and not is_mepz_priority_news(article):
            global_selected_count += 1

    return selected

def group_items(items: List[NewsItem]) -> Dict[str, List[NewsItem]]:
    grouped: Dict[str, List[NewsItem]] = {category: [] for category in CATEGORY_ORDER}
    for item in items:
        grouped.setdefault(item.category, [])
        grouped[item.category].append(item)
    return {category: value for category, value in grouped.items() if value}


def build_category_message(category: str, items: List[NewsItem], slot_label: str = "") -> str:
    timestamp = now_local().strftime("%d-%m-%Y %H:%M")

    title_line = "ðŸ“° *Trade Intelligence Update*"
    if slot_label:
        title_line = f"ðŸ“° *Trade Intelligence Update* | {slot_label}"

    lines = [
        get_greeting(),
        f"{title_line} | ðŸ“… {timestamp}",
        "",
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
        f"*{category}*",
        "â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”",
        "",
    ]

    for index, item in enumerate(items, start=1):
        lines.append(item.plain_block(index=index))
        lines.append("")
        lines.append("â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€")
        lines.append("")

    lines.append(f"ðŸ“Š Full Data: {Path(EXCEL_FILE).parent}")
    return "\n".join(lines).strip()


def build_plain_message(items: List[NewsItem], slot_label: str = "") -> str:
    timestamp = now_local().strftime("%d-%m-%Y %H:%M")
    grouped = group_items(items)

    title_line = "ðŸ“° *Trade Intelligence Update*"
    if slot_label:
        title_line = f"ðŸ“° *Trade Intelligence Update* | {slot_label}"

    lines = [get_greeting(), f"{title_line} | ðŸ“… {timestamp}", ""]

    for category, news_list in grouped.items():
        lines.append("â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”")
        lines.append(f"*{category}*")
        lines.append("â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”â”")
        lines.append("")

        for index, item in enumerate(news_list, start=1):
            lines.append(item.plain_block(index=index))
            lines.append("")
            lines.append("â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€")
            lines.append("")

    lines.append(f"ðŸ“Š Full Data: {Path(EXCEL_FILE).parent}")
    return "\n".join(lines).strip()


def post_text_to_teams(message_text: str) -> bool:
    if is_placeholder(TEAMS_WEBHOOK_URL):
        print("Teams webhook is missing. Paste your webhook in TEAMS_WEBHOOK_URL.")
        return False

    payload = {"text": message_text}

    try:
        response = requests.post(
            TEAMS_WEBHOOK_URL,
            headers={"Content-Type": "application/json"},
            json=payload,
            timeout=30,
        )

        print("Teams response status:", response.status_code)
        print("Teams response body:", response.text[:500])

        return 200 <= response.status_code < 300

    except requests.RequestException as exc:
        print(f"Teams post error: {exc}")
        return False


def post_to_teams_by_category(items: List[NewsItem], slot_label: str = "") -> bool:
    grouped = group_items(items)
    if not grouped:
        return False

    all_success = True
    print("Posting to Teams webhook:", safe_webhook_display())

    for category, category_items in grouped.items():
        message = build_category_message(category, category_items, slot_label=slot_label)
        print(f"Sending category separately: {category} | Count: {len(category_items)}")
        success = post_text_to_teams(message)

        if not success:
            print("Teams failed. Continuing with PDF generation.")

        time.sleep(1.5)

    return all_success


def save_plain_output(items: List[NewsItem], slot_label: str = "") -> Path:
    file_path = ensure_output_dir() / f"trade_update_{now_local().strftime('%Y-%m-%d_%H-%M-%S')}.txt"
    file_path.write_text(build_plain_message(items, slot_label=slot_label), encoding="utf-8")
    return file_path


def update_history_and_usage(items: List[NewsItem], history: Dict[str, Dict], usage: Dict) -> None:
    for item in items:
        history[item.fingerprint] = {
            "title": item.title,
            "link": item.link,
            "category": item.category,
            "event_key": duplicate_event_key(
                RawArticle(
                    title=item.title,
                    link=item.link,
                    published=item.published,
                    source=item.source,
                    description="",
                )
            ),
            "sent_at": now_local().isoformat(timespec="seconds"),
        }

    usage["news_sent"] = int(usage.get("news_sent", 0)) + len(items)
    save_sent_history(history)
    save_daily_usage(usage)


def run_slot(slot: Dict, raw_articles: List[RawArticle], history: Dict[str, Dict], usage: Dict, dry_run: bool = False) -> int:
    print(f"Processing slot: {slot['label']} | Limit: {slot['limit']}")

    items = select_news_items(raw_articles, history, usage, desired_limit=slot["limit"])
    print(f"Selected news for slot {slot['id']}: {len(items)}")

    if not items:
        print(f"No fresh unique news for slot: {slot['label']}.")
        mark_slot_sent(usage, slot, 0)
        return 0

    plain_file = save_plain_output(items, slot_label=slot["label"])
    append_items_to_excel(items)

    setup_database()

    sqlite_saved_count = 0

    for item in items:
        saved = insert_news({
            "date": now_local().strftime("%Y-%m-%d"),
            "category": item.category,
            "title": item.title,
            "source": item.source,
            "link": item.link,
            "published": item.published.strftime("%Y-%m-%d %H:%M:%S") if item.published else "",
            "insight_heading": item.insight_heading,
            "insight_text": item.insight_text,
            "trade_impact": item.trade_impact,
            "sez_relevance": item.sez_relevance,
            "tap_relevance": item.tap_relevance,
            "hashtags": item.hashtags,
            "fingerprint": item.fingerprint,
            "gemini_used": "Yes" if item.gemini_used else "No",
        })

        if saved:
            sqlite_saved_count += 1

    print(f"SQLite records saved: {sqlite_saved_count}")

    if dry_run:
        print(f"Dry run only. Output saved to: {plain_file}")
        return len(items)

    update_history_and_usage(items, history, usage)
    mark_slot_sent(usage, slot, len(items))

    posted = post_to_teams_by_category(items, slot_label=slot["label"])

    if posted:
        print("Teams post completed.")
    else:
        print(f"Teams failed or skipped. Output saved to: {plain_file}")

    return len(items)


def run_once(dry_run: bool = False, force: bool = False) -> int:
    init_db()
    print("SQLite database ready.")
    print("Starting Trade Intelligence Bot run...")

    ensure_output_dir()
    setup_excel()

    usage = load_daily_usage()
    history = load_sent_history()

    print(f"Daily Gemini summary usage: {usage.get('gemini_summaries', 0)}/{MAX_GEMINI_SUMMARIES_PER_DAY}")
    print(f"Daily news sent usage: {usage.get('news_sent', 0)}/{MAX_NEWS_PER_DAY}")
    teams_allowed = True
    if usage.get("news_sent", 0) >= MAX_NEWS_PER_DAY:
        print("Daily maximum news limit reached. No Teams message will be sent.")
        print("SQLite dashboard saving will continue.")
        teams_allowed = False

    if force:
        due_slots = [
            {
                "id": f"manual_{now_local().strftime('%H%M%S')}",
                "label": "ðŸ§ª Manual Test Run",
                "start": "00:00",
                "cutoff": "23:59",
                "limit": 5,
            }
        ]
    else:
        due_slots = get_due_news_slots(usage)

    if not due_slots:
        due_slots = [
            {
                "id": f"regular_run_{now_local().strftime('%H%M%S')}",
                "label": "ðŸ“° Trade Intelligence Update",
                "start": "00:00",
                "cutoff": "23:59",
                "limit": MAX_NEWS_PER_RUN,
            }
        ]

    raw_articles = collect_raw_articles()
    print(f"Collected raw articles: {len(raw_articles)}")

    fresh_count = sum(1 for article in raw_articles if is_fresh_article(article))
    print(f"Fresh articles within {MAX_ARTICLE_AGE_HOURS} hours: {fresh_count}")

    total_sent = 0

    for slot in due_slots:
        sent_count = run_slot(slot, raw_articles, history, usage, dry_run=dry_run)
        total_sent += sent_count
        history = load_sent_history()
        usage = load_daily_usage()

    print(f"Total news processed in this run: {total_sent}")
    print(f"Excel updated: {EXCEL_FILE}")

    return total_sent


def main() -> None:
    parser = argparse.ArgumentParser(description="Professional Trade Intelligence News Bot")
    parser.add_argument("--once", action="store_true", help="Run once and exit")
    parser.add_argument("--dry-run", action="store_true", help="Print and save output without sending to Teams")
    parser.add_argument("--force", action="store_true", help="Force one manual test run with 5 news")
    args = parser.parse_args()

    if args.once:
        run_once(dry_run=args.dry_run, force=args.force)
        return

    print("Trade Intelligence Bot is running continuously.")
    print(f"Interval: {RUN_INTERVAL_SECONDS} seconds")

    while True:
        try:
            run_once(dry_run=args.dry_run, force=False)
        except Exception as exc:
            print(f"Main loop error: {exc}")

        time.sleep(RUN_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()


