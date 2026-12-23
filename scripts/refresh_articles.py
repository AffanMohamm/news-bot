import json
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote
import requests

OUT_PATH = Path("docs/articles.json")
MAX_PER_RUN = 15
MAX_DAILY_GEMINI = 30
KEEP_DAYS = 7
IST = timezone(timedelta(hours=5, minutes=30))

GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
]

FEEDS = [
    ("TRADE UPDATES", "https://news.google.com/rss/search?q=India+export+import+FTA+trade+deal+when:7d&hl=en-IN&gl=IN&ceid=IN:en"),
    ("LOGISTICS & INDUSTRIAL", "https://news.google.com/rss/search?q=India+port+cargo+shipping+logistics+freight+when:7d&hl=en-IN&gl=IN&ceid=IN:en"),
    ("MANUFACTURING & INDUSTRY", "https://news.google.com/rss/search?q=India+manufacturing+semiconductor+electronics+factory+when:7d&hl=en-IN&gl=IN&ceid=IN:en"),
    ("POLICY & COMPLIANCE", "https://news.google.com/rss/search?q=DGFT+OR+customs+duty+OR+FEMA+OR+rules+of+origin+when:7d&hl=en-IN&gl=IN&ceid=IN:en"),
    ("ECONOMY & FINANCE", "https://news.google.com/rss/search?q=India+rupee+OR+trade+deficit+OR+RBI+trade+when:7d&hl=en-IN&gl=IN&ceid=IN:en"),
    ("SEZ UPDATES", "https://news.google.com/rss/search?q=SEZ+India+OR+MEPZ+OR+KASEZ+OR+SEEPZ+OR+NSEZ+when:7d&hl=en-IN&gl=IN&ceid=IN:en"),
    ("GLOBAL & EMERGING TRADE", "https://news.google.com/rss/search?q=global+trade+supply+chain+EV+tariffs+India+when:7d&hl=en-IN&gl=IN&ceid=IN:en"),
]

def ist_now():
    now = datetime.now(IST)
    return now, now.strftime("%Y-%m-%d"), now.strftime("%I:%M %p IST")

def parse_pub_date(raw_pub, fallback_dt):
    if raw_pub:
        try:
            dt = parsedate_to_datetime(raw_pub.strip())
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            dt_ist = dt.astimezone(IST)
            return dt_ist, dt_ist.strftime("%Y-%m-%d"), dt_ist.strftime("%I:%M %p IST")
        except Exception:
            pass
    return None, "", ""

URL_DATE_RE = re.compile(r"/(20\d{2})/(\d{2})/(\d{2})(?:/|$)")
EVERGREEN_RE = re.compile(r"/(intelligence|exploring-|upsc-notes|list-map-initiatives)(?:/|$)", re.I)

def is_stale_or_evergreen_url(url, now_dt, days=KEEP_DAYS):
    u = str(url or "").strip()
    if not u or u == "#top":
        return False
    if EVERGREEN_RE.search(u):
        return True
    m = URL_DATE_RE.search(u)
    if m:
        try:
            d = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))).date()
            cutoff = (now_dt - timedelta(days=days)).date()
            return d < cutoff or d > now_dt.date()
        except Exception:
            return False
    return False

def is_within_days(date_str, now_dt, days=KEEP_DAYS):
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", str(date_str or "").strip())
    if not m:
        return False
    try:
        d = datetime.strptime(m.group(1), "%Y-%m-%d").date()
        cutoff = (now_dt - timedelta(days=days)).date()
        today = now_dt.date()
        return cutoff <= d <= today
    except Exception:
        return False

def load_existing(now_dt):
    if not OUT_PATH.exists():
        return []
    try:
        data = json.loads(OUT_PATH.read_text(encoding="utf-8"))
        rows = data if isinstance(data, list) else data.get("articles", [])
        if not isinstance(rows, list):
            return []
        return [a for a in rows if is_within_days(a.get("date"), now_dt, KEEP_DAYS)]
    except Exception:
        return []

def fetch_rss_items(now_dt, limit_per_feed=6):
    found = []
    for category, url in FEEDS:
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            root = ET.fromstring(resp.content)
            for node in root.findall("./channel/item")[:limit_per_feed]:
                title = (node.findtext("title") or "").strip()
                link = (node.findtext("link") or "#top").strip()
                pub_raw = (node.findtext("pubDate") or "").strip()
                dt_ist, d_str, t_str = parse_pub_date(pub_raw, now_dt)
                # Strict guard: reject missing or stale/future RSS dates
                if not dt_ist or not is_within_days(d_str, now_dt, KEEP_DAYS) or is_stale_or_evergreen_url(link, now_dt, KEEP_DAYS):
                    continue
                src_el = node.find("source")
                source = (src_el.text if src_el is not None and src_el.text else "").strip()
                if not source and " - " in title:
                    source = title.rsplit(" - ", 1)[-1].strip()
                if not source:
                    source = "Trade Desk"
                if title:
                    found.append({
                        "title": title,
                        "source": source,
                        "category": category,
                        "date": d_str,
                        "time": t_str,
                        "url": link if link.startswith(("http://", "https://")) else "#top",
                    })
        except Exception as exc:
            print(f"Feed warning ({category}): {exc}")
    # Prefer today's items first, then newest inside rolling 7 days
    found.sort(key=lambda x: (x["date"], x["time"]), reverse=True)
    return found

STOP_WORDS = {
    "india", "trade", "news", "says", "with", "from", "into", "after", "amid",
    "deal", "deals", "pact", "pacts", "update", "updates", "report", "live"
}

def canon_url(u):
    s = str(u or "").strip()
    if not s or s == "#top":
        return ""
    s = re.sub(r"^https?://(www\.)?", "", s, flags=re.I)
    s = s.split("?", 1)[0].split("#", 1)[0].rstrip("/").lower()
    return s

def title_tokens(t):
    words = re.findall(r"[a-z0-9]+", str(t or "").lower())
    return {w for w in words if len(w) > 3 and w not in STOP_WORDS}

def is_repetitive_title(title, token_pool, threshold=0.45):
    cur = title_tokens(title)
    if len(cur) < 3:
        return False
    for prev in token_pool:
        inter = len(cur & prev)
        union = len(cur | prev)
        if union and (inter / union) >= threshold:
            return True
    return False

def fallback_notes(item):
    return {
        "summary": f"{item['title']}. Tracked by MEPZ Daily Trade Intelligence for export-import relevance.",
        "trade_note": "Monitors export-import movement, tariff shifts, and bilateral trade impact.",
        "sez_note": "Assesses compliance, customs flow, and operational relevance for SEZ units.",
        "tap_note": "Highlights implications for Tamil Nadu, Puducherry, and A&N trade stakeholders.",
        "tags": ["#MEPZ", "#TradeUpdate", "#ExportGrowth", "#TAPRegion", "#GlobalTrade"],
        "ai_summarized": False,
    }

def gemini_enrich(item, api_key):
    fb = fallback_notes(item)
    if not api_key:
        return fb
    prompt = (
        "Return ONLY valid JSON with keys: summary, trade_note, sez_note, tap_note, tags (list of 5 hashtags).\n"
        f"Headline: {item['title']}\n"
        f"Source: {item['source']}\n"
        f"Category: {item['category']}\n"
        "Keep summary, trade_note, sez_note, and tap_note concise (1-2 sentences each)."
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
    }
    for model in GEMINI_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={quote(api_key)}"
        try:
            resp = requests.post(url, json=payload, timeout=20)
            if resp.status_code == 429:
                time.sleep(2.0)
                continue
            if not resp.ok:
                print(f"Gemini {model} HTTP {resp.status_code} for: {item['title'][:45]}")
                continue
            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I).strip()
            parsed = json.loads(text)
            tags = parsed.get("tags") or fb["tags"]
            if not isinstance(tags, list):
                tags = fb["tags"]
            return {
                "summary": str(parsed.get("summary") or fb["summary"]).strip(),
                "trade_note": str(parsed.get("trade_note") or fb["trade_note"]).strip(),
                "sez_note": str(parsed.get("sez_note") or fb["sez_note"]).strip(),
                "tap_note": str(parsed.get("tap_note") or fb["tap_note"]).strip(),
                "tags": [str(t).strip() for t in tags if str(t).strip()],
                "ai_summarized": True,
            }
        except Exception as exc:
            print(f"Gemini {model} fallback ({item['title'][:35]}): {exc}")
    return fb

def purge_old_supabase(supabase_url, service_key, cutoff_day):
    if not supabase_url or not service_key:
        return
    endpoint = supabase_url.rstrip("/") + "/rest/v1/articles"
    headers = {
        "apikey": service_key,
        "Authorization": f"Bearer {service_key}",
        "Prefer": "return=minimal",
    }
    try:
        r = requests.delete(endpoint, headers=headers, params={"published_date": f"lt.{cutoff_day}"}, timeout=20)
        if r.ok:
            print(f"Supabase 7-day purge OK (< {cutoff_day})")
        else:
            print(f"Supabase purge HTTP {r.status_code}: {r.text[:150]}")
    except Exception as exc:
        print(f"Supabase purge warning: {exc}")
def push_to_supabase(articles, supabase_url, service_key):
    if not supabase_url or not service_key or not articles:
        return 0
    endpoint = supabase_url.rstrip("/") + "/rest/v1/articles"
    headers = {
        "apikey": service_key,
        "Authorization": f"Bearer {service_key}",
        "Content-Type": "application/json",
        "Prefer": "return=minimal",
    }
    rows = [
        {
            "title": a["title"],
            "url": a["url"],
            "source": a["source"],
            "published_date": f"{a['date']} {a['time']}",
            "category": a["category"],
            "country": "India",
        }
        for a in articles
    ]
    try:
        r = requests.post(endpoint, headers=headers, json=rows, timeout=20)
        if r.ok:
            print(f"Supabase insert OK: {len(rows)} rows")
            return len(rows)
        print(f"Supabase HTTP {r.status_code}: {r.text[:200]}")
    except Exception as exc:
        print(f"Supabase warning: {exc}")
    return 0

def main():
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    supabase_url = os.environ.get("SUPABASE_URL", "").strip()
    service_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()

    now_dt, date_str, time_str = ist_now()
    existing_articles = load_existing(now_dt)
    seen_titles = {str(a.get("title", "")).strip().lower() for a in existing_articles}
    seen_urls = {canon_url(a.get("url", "")) for a in existing_articles if canon_url(a.get("url", ""))}
    seen_token_pools = [title_tokens(a.get("title", "")) for a in existing_articles]

    already_ai_today = sum(
        1 for a in existing_articles
        if str(a.get("date", "")).startswith(date_str) and a.get("ai_summarized") is True
    )
    run_budget = min(MAX_PER_RUN, max(0, MAX_DAILY_GEMINI - already_ai_today))

    fresh_candidates = fetch_rss_items(now_dt, limit_per_feed=6)
    new_articles = []
    gemini_used = 0

    for item in fresh_candidates:
        key = item["title"].strip().lower()
        u_key = canon_url(item.get("url", ""))
        if key in seen_titles or (u_key and u_key in seen_urls) or is_repetitive_title(item["title"], seen_token_pools):
            continue
        seen_titles.add(key)
        if u_key:
            seen_urls.add(u_key)
        seen_token_pools.append(title_tokens(item["title"]))

        if gemini_used < run_budget and api_key:
            notes = gemini_enrich(item, api_key)
            if notes.get("ai_summarized"):
                gemini_used += 1
                time.sleep(0.6)
        else:
            notes = fallback_notes(item)

        new_articles.append({
            **item,
            **notes,
        })

    purge_old_supabase(supabase_url, service_key, (now_dt - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d"))
    push_to_supabase(new_articles, supabase_url, service_key)

    combined = [a for a in (new_articles + existing_articles) if is_within_days(a.get("date"), now_dt, KEEP_DAYS) and not is_stale_or_evergreen_url(a.get("url"), now_dt, KEEP_DAYS)]
    combined.sort(
        key=lambda a: (
            str(a.get("date") or "")[:10],
            1 if a.get("ai_summarized") is True else 0,
            str(a.get("time") or ""),
        ),
        reverse=True,
    )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(
        json.dumps(
            {
                "exported_at": f"{date_str}T{time_str}",
                "retention_days": KEEP_DAYS,
                "gemini_cap_per_run": MAX_PER_RUN,
                "gemini_cap_daily": MAX_DAILY_GEMINI,
                "gemini_used_this_run": gemini_used,
                "gemini_used_today": already_ai_today + gemini_used,
                "total_db_articles": len(combined),
                "articles": combined,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"Saved {len(combined)} strict 7-day articles ({len(new_articles)} new, AI used: {gemini_used}/{run_budget}).")

if __name__ == "__main__":
    main()