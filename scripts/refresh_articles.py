import json
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote
import requests

OUT_PATH = Path("docs/articles.json")
MAX_PER_RUN = 15
MAX_DAILY_GEMINI = 30
KEEP_DAYS = 7

FEEDS = [
    ("TRADE UPDATES", "https://news.google.com/rss/search?q=India+export+import+FTA+trade+deal&hl=en-IN&gl=IN&ceid=IN:en"),
    ("LOGISTICS & INDUSTRIAL", "https://news.google.com/rss/search?q=India+port+cargo+shipping+logistics+freight+export&hl=en-IN&gl=IN&ceid=IN:en"),
    ("MANUFACTURING & INDUSTRY", "https://news.google.com/rss/search?q=India+manufacturing+semiconductor+electronics+textile+factory+exports&hl=en-IN&gl=IN&ceid=IN:en"),
    ("POLICY & COMPLIANCE", "https://news.google.com/rss/search?q=DGFT+OR+customs+duty+OR+FEMA+OR+rules+of+origin+India+trade&hl=en-IN&gl=IN&ceid=IN:en"),
    ("ECONOMY & FINANCE", "https://news.google.com/rss/search?q=India+rupee+OR+trade+deficit+OR+RBI+trade+OR+export+finance&hl=en-IN&gl=IN&ceid=IN:en"),
    ("SEZ UPDATES", "https://news.google.com/rss/search?q=SEZ+India+OR+MEPZ+OR+KASEZ+OR+SEEPZ+OR+NSEZ+OR+CSEZ+OR+VSEZ+OR+FSEZ&hl=en-IN&gl=IN&ceid=IN:en"),
    ("GLOBAL & EMERGING TRADE", "https://news.google.com/rss/search?q=global+trade+supply+chain+EV+semiconductor+tariffs+India&hl=en-IN&gl=IN&ceid=IN:en"),
]

def ist_now():
    ist = timezone(timedelta(hours=5, minutes=30))
    now = datetime.now(ist)
    return now, now.strftime("%Y-%m-%d"), now.strftime("%I:%M %p IST")

def load_existing():
    if not OUT_PATH.exists():
        return {"articles": []}
    try:
        data = json.loads(OUT_PATH.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return {"articles": data}
        if isinstance(data, dict) and isinstance(data.get("articles"), list):
            return data
    except Exception:
        pass
    return {"articles": []}

def fetch_rss_items(limit_per_feed=5):
    found = []
    for category, url in FEEDS:
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            root = ET.fromstring(resp.content)
            for node in root.findall("./channel/item")[:limit_per_feed]:
                title = (node.findtext("title") or "").strip()
                link = (node.findtext("link") or "#top").strip()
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
                        "url": link if link.startswith(("http://", "https://")) else "#top",
                    })
        except Exception as exc:
            print(f"Feed warning ({category}): {exc}")
    return found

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
        "Return ONLY valid JSON with keys: summary, trade_note, sez_note, tap_note, tags (list of 6 hashtags).\n"
        f"Headline: {item['title']}\n"
        f"Source: {item['source']}\n"
        f"Category: {item['category']}\n"
        "Keep summary, trade_note, sez_note, and tap_note concise (2 sentences each)."
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={quote(api_key)}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2},
    }
    try:
        resp = requests.post(url, json=payload, timeout=20)
        if not resp.ok:
            print(f"Gemini HTTP {resp.status_code} for: {item['title'][:50]}")
            return fb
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
        print(f"Gemini parse fallback ({item['title'][:40]}): {exc}")
        return fb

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
    cutoff_day = (now_dt - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")

    existing_data = load_existing()
    existing_articles = [
        a for a in existing_data.get("articles", [])
        if str(a.get("date", ""))[:10] >= cutoff_day
    ]
    seen_titles = {str(a.get("title", "")).strip().lower() for a in existing_articles}

    already_ai_today = sum(
        1 for a in existing_articles
        if str(a.get("date", "")).startswith(date_str) and a.get("ai_summarized") is True
    )
    run_budget = min(MAX_PER_RUN, max(0, MAX_DAILY_GEMINI - already_ai_today))

    fresh_candidates = fetch_rss_items(limit_per_feed=5)
    new_articles = []
    gemini_used = 0

    for item in fresh_candidates:
        key = item["title"].strip().lower()
        if key in seen_titles:
            continue
        seen_titles.add(key)

        if gemini_used < run_budget and api_key:
            notes = gemini_enrich(item, api_key)
            if notes.get("ai_summarized"):
                gemini_used += 1
        else:
            notes = fallback_notes(item)

        new_articles.append({
            "title": item["title"],
            "source": item["source"],
            "category": item["category"],
            "date": date_str,
            "time": time_str,
            "url": item["url"],
            **notes,
        })

    push_to_supabase(new_articles, supabase_url, service_key)

    combined = new_articles + existing_articles
    combined.sort(
        key=lambda a: (
            1 if a.get("ai_summarized") is True else 0,
            str(a.get("date") or "")[:10],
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
    print(f"Saved {len(combined)} rolling 7-day articles across 7 categories ({len(new_articles)} new, AI used: {gemini_used}/{run_budget}).")

if __name__ == "__main__":
    main()