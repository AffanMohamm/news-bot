import re
import time
import html
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

try:
    from database import init_db, save_article, get_connection
except ImportError:
    from database import init_db, save_article
    get_connection = None


INDIA_TZ = ZoneInfo("Asia/Kolkata")

MAX_LINKS_PER_SEZ = 35
REQUEST_TIMEOUT = 8

# Some official websites timeout or block Python requests.
# Keep them skipped here so the collector does not get stuck.
SKIP_OFFICIAL_SITES = {
    "VSEZ - Visakhapatnam",
}


CENTRAL_SEZ_SITES = {
    "KASEZ - Kandla SEZ": {
        "source": "KASEZ Official Website",
        "hashtag": "#KASEZ",
        "pages": [
            "https://kasez.gov.in/",
            "https://kasez.gov.in/home/homepage-01/",
        ],
    },
    "SEEPZ - Mumbai": {
        "source": "SEEPZ Official Website",
        "hashtag": "#SEEPZ",
        "pages": [
            "https://seepz.gov.in/",
            "https://seepz.gov.in/maharashtra",
        ],
    },
    "NSEZ - Noida": {
        "source": "NSEZ Official Website",
        "hashtag": "#NSEZ",
        "pages": [
            "https://nsez.gov.in/Home.aspx",
        ],
    },
    "CSEZ - Cochin": {
        "source": "CSEZ Official Website",
        "hashtag": "#CSEZ",
        "pages": [
            "https://csez.com/",
            "https://www.csez.com/",
            "http://csez.com/",
            "http://www.csez.com/",
        ],
    },
    "VSEZ - Visakhapatnam": {
        "source": "VSEZ Official Website",
        "hashtag": "#VSEZ",
        "pages": [
            "https://vsez.gov.in/",
            "https://vsez.gov.in/whats-new/",
            "http://vsez.gov.in/",
            "http://vsez.gov.in/whats-new/",
            "https://www.vsez.gov.in/",
            "https://www.vsez.gov.in/whats-new/",
        ],
    },
    "FSEZ - Falta": {
        "source": "FSEZ Official Website",
        "hashtag": "#FSEZ",
        "pages": [
            "https://fsez.gov.in/",
            "https://fsez.gov.in/infra.php",
            "https://fsez.gov.in/about-fsez.php",
        ],
    },
}


IMPORTANT_TERMS = [
    "investment",
    "investor",
    "mou",
    "memorandum",
    "partnership",
    "infrastructure",
    "development",
    "authority",
    "agenda",
    "minutes",
    "uac",
    "meeting",
    "notification",
    "circular",
    "announcement",
    "press release",
    "news",
    "tender",
    "notice",
    "unit",
    "allotment",
    "lease",
    "plot",
    "factory",
    "sdf",
    "export",
    "import",
    "customs",
    "logistics",
    "employment",
    "approval",
    "scheme",
    "reimbursement",
    "whats new",
    "what's new",
    "latest",
    "update",
]


SKIP_TERMS = [
    "home",
    "about us",
    "contact",
    "feedback",
    "sitemap",
    "site map",
    "privacy",
    "terms",
    "disclaimer",
    "login",
    "screen reader",
    "skip to main",
    "language",
    "copyright",
    "help",
    "faq",
]


def clean_text(value):
    value = html.unescape(str(value or ""))
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def normalize(value):
    value = clean_text(value).lower()
    value = re.sub(r"[^a-z0-9 ]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def title_key(value):
    value = normalize(value)

    stop_words = {
        "the", "a", "an", "of", "to", "in", "on", "for", "and",
        "with", "from", "by", "at", "as", "is", "are", "new", "latest"
    }

    words = [word for word in value.split() if word not in stop_words]

    return " ".join(words[:14])


def is_useful_link_text(text):
    text_clean = clean_text(text)
    text_norm = normalize(text_clean)

    if len(text_clean) < 8:
        return False

    if len(text_clean) > 240:
        return False

    if text_norm in SKIP_TERMS:
        return False

    for skip in SKIP_TERMS:
        if text_norm == normalize(skip):
            return False

    for term in IMPORTANT_TERMS:
        if normalize(term) in text_norm:
            return True

    # Official websites sometimes use update text without keywords.
    # Keep formal looking titles even if keywords are missing.
    if any(char.isdigit() for char in text_clean) and len(text_clean) > 18:
        return True

    return False


def is_valid_url(url):
    if not url:
        return False

    parsed = urlparse(url)

    if parsed.scheme not in ["http", "https"]:
        return False

    if url.lower().endswith((".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".css", ".js")):
        return False

    return True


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


def build_url_variants(url):
    variants = []

    def add(value):
        if value and value not in variants:
            variants.append(value)

    add(url)

    if url.startswith("https://"):
        add("http://" + url[len("https://"):])

    if url.startswith("http://"):
        add("https://" + url[len("http://"):])

    if "://" in url:
        scheme, rest = url.split("://", 1)

        if not rest.startswith("www."):
            add(scheme + "://www." + rest)

            if scheme == "https":
                add("http://www." + rest)
            else:
                add("https://www." + rest)

    return variants


def fetch_page(url):
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-IN,en;q=0.9",
        "Connection": "close",
    }

    try:
        requests.packages.urllib3.disable_warnings()
    except Exception:
        pass

    last_error = None

    for candidate_url in build_url_variants(url):
        for verify_ssl in [True, False]:
            try:
                response = requests.get(
                    candidate_url,
                    headers=headers,
                    timeout=REQUEST_TIMEOUT,
                    verify=verify_ssl,
                    allow_redirects=True,
                )

                if response.status_code < 400 and len(response.text.strip()) > 100:
                    return response.text

                last_error = f"{candidate_url} returned HTTP {response.status_code}"

            except Exception as error:
                last_error = f"{candidate_url} failed: {error}"

    raise RuntimeError(last_error or "All URL variants failed")




def extract_links_from_page(category_name, site_info, page_url):
    html_text = fetch_page(page_url)
    soup = BeautifulSoup(html_text, "html.parser")

    links = []

    for tag in soup.find_all("a"):
        text = clean_text(tag.get_text(" "))
        href = clean_text(tag.get("href", ""))

        if not text or not href:
            continue

        full_url = urljoin(page_url, href)

        if not is_valid_url(full_url):
            continue

        if not is_useful_link_text(text):
            continue

        links.append({
            "title": text,
            "url": full_url,
            "source": site_info["source"],
            "category": category_name,
            "page_url": page_url,
        })

    # Also collect headings as official page updates if no link is present.
    for tag in soup.find_all(["h1", "h2", "h3", "h4", "li"]):
        text = clean_text(tag.get_text(" "))

        if not is_useful_link_text(text):
            continue

        links.append({
            "title": text,
            "url": page_url,
            "source": site_info["source"],
            "category": category_name,
            "page_url": page_url,
        })

    return links


def build_summary(title, category_name, source):
    return f"{title} - Official update collected from {source} for {category_name}."


def build_quick_note(category_name):
    return (
        f"This is an official update linked to {category_name}. "
        f"Review it for investment, MoU, infrastructure, UAC, notification, circular, "
        f"unit approval, export performance or SEZ development relevance."
    )


def save_links(category_name, site_info, links, existing_titles, existing_urls):
    saved_count = 0
    skipped_count = 0

    for item in links[:MAX_LINKS_PER_SEZ]:
        title = clean_text(item["title"])
        url = clean_text(item["url"])
        key = title_key(title)

        if not title or not url:
            skipped_count += 1
            continue

        if url in existing_urls:
            skipped_count += 1
            continue

        if key in existing_titles:
            skipped_count += 1
            continue

        now_text = datetime.now(INDIA_TZ).strftime("%Y-%m-%d %H:%M:%S")

        article = {
            "title": title,
            "url": url,
            "source": site_info["source"],
            "published_date": now_text,
            "category": category_name,
            "summary": build_summary(title, category_name, site_info["source"]),
            "trade_impact": "",
            "sez_relevance": build_quick_note(category_name),
            "tap_relevance": "",
            "hashtags": f"#CentralSEZ {site_info['hashtag']} #OfficialUpdate #SEZDevelopment",
            "raw_text": "Official Central SEZ Website Collector",
        }

        result = save_article(article)

        if result:
            saved_count += 1
            existing_titles.add(key)
            existing_urls.add(url)
        else:
            skipped_count += 1

    return saved_count, skipped_count


def main():
    init_db()

    existing_titles, existing_urls = load_existing_signatures()

    grand_saved = 0
    grand_skipped = 0

    print("=" * 70)
    print("Official Central SEZ Website Collector")
    print("=" * 70)

    for category_name, site_info in CENTRAL_SEZ_SITES.items():
        print("")
        print("SEZ:", category_name)

        if category_name in SKIP_OFFICIAL_SITES:
            print("Skipped official website collection because this site is timing out.")
            print("VSEZ news can still come from Google News / central_sez_month_collector.py.")
            continue

        all_links = []

        for page_url in site_info["pages"]:
            print("Reading:", page_url)

            try:
                links = extract_links_from_page(category_name, site_info, page_url)
                all_links.extend(links)
                print("Useful links found:", len(links))

            except Exception as error:
                print("Failed:", error)

            time.sleep(1)

        # Deduplicate inside same SEZ before saving.
        unique_links = []
        seen = set()

        for item in all_links:
            key = clean_text(item["url"]) or title_key(item["title"])

            if key in seen:
                continue

            seen.add(key)
            unique_links.append(item)

        saved, skipped = save_links(
            category_name,
            site_info,
            unique_links,
            existing_titles,
            existing_urls,
        )

        print("Saved:", saved, "| Duplicate/Skipped:", skipped)

        grand_saved += saved
        grand_skipped += skipped

    print("")
    print("=" * 70)
    print("Official Central SEZ website collection finished.")
    print("Total saved:", grand_saved)
    print("Total duplicate/skipped:", grand_skipped)
    print("=" * 70)


if __name__ == "__main__":
    main()
