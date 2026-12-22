import json
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote
import requests

OUT_PATH = Path("docs/articles.json")
MAX_PER_RUN = 15   # 15 morning + 15 evening = 30 Gemini summaries/day
MAX_DAILY_GEMINI = 30

FEEDS = [
    ("TRADE UPDATES", "https://news.google.com/rss/search?q=India+export+import+trade+updates&hl=en-IN&gl=IN&ceid=IN:en"),
    ("FTA Desk", "https://news.google.com/rss/search?q=India+FTA+OR+EFTA+OR+free+trade+agreement+US+EU+Canada&hl=en-IN&gl=IN&ceid=IN:en"),
    ("MEPZ / TAP Desk", "https://news.google.com/rss/search?q=MEPZ+OR+Chennai+Port+OR+VOC+Port+OR+Tamil+Nadu+exports&hl=en-IN&gl=IN&ceid=IN:en"),
    ("LOGISTICS & INDUSTRIAL", "https://news.google.com/rss/search?q=India+logistics+cargo+port+industrial+exports&hl=en-IN&gl=IN&ceid=IN:en"),
    ("SEZ UPDATES", "https://news.google.com/rss/search?q=Special+Economic+Zone+India+KASEZ+OR+NSEZ+OR+CSEZ+OR+VSEZ+OR+FSEZ&hl=en-IN&gl=IN&ceid=IN:en"),
    ("India Desk", "https://news.google.com/rss/search?q=India+export+import+commerce+policy&hl=en-IN&gl=IN&ceid=IN:en"),
]

def ist_now():
    ist = timezone(timedelta(hours=5, minutes=30))
    now = datetime.now(ist)
    return now.strftime("%Y-%m-%d"), now.strftime("%I:%M %p IST")

def load_existing():
    if not OUT_PATH.exists():
        return {"total_db_articles": 5932, "articles": []}
    try:
        data = json.loads(OUT_PATH.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return {"total_db_articles": max(5932, len(data)), "articles": data}
        if isinstance(data, dict) and isinstance(data.get("articles"), list):
            return data
    except Exception:
        pass
    return {"total_db_articles": 5932, "articles": []}

def fetch_rss_items(limit_per_feed=8):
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

def gemini_enrich(item, api_key):
    fallback = {
        "summary": f"{item['title']}. Tracked for MEPZ daily export-import briefing.",
        "trade_note": "Monitors export-import movement, tariff shifts, and bilateral trade impact.",
        "sez_note": "Assesses compliance, customs flow, and operational relevance for SEZ units.",
        "tap_note": "Highlights implications for Tamil Nadu, Puducherry, and A&N trade stakeholders."
        "tags": ["#MEPZ", "#TradeIntelligence"],
        "ai_summarized": False,
    }
    if not api_key:
        return fallback

    prompt = (
        "Return ONLY valid JSON with keys: summary, trade_note, sez_note, tap_note, tags (list of 5 hashtags).\n"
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
            return fallback
        text = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I).strip()
        parsed = json.loads(text)
        tags = parsed.get("tags") or fallback["tags"]
        if not isinstance(tags, list):
            tags = fallback["tags"]
        return {
            "summary": str(parsed.get("summary") or "").strip(),
            "trade_note": str(parsed.get("trade_note") or "").strip(),
            "sez_note": str(parsed.get("sez_note") or "").strip(),
            "tap_note": str(parsed.get("tap_note") or "").strip(),
            "tags": [str(t).strip() for t in tags if str(t).strip()],
            "ai_summarized": True,
        }
    except Exception as exc:
        print(f"Gemini parse fallback ({item['title'][:40]}): {exc}")
        return fallback

def main():
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    existing_data = load_existing()
    existing_articles = existing_data.get("articles", [])
    seen_titles = {str(a.get("title", "")).strip().lower() for a in existing_articles}

    date_str, time_str = ist_now()
    already_ai_today = sum(
        1 for a in existing_articles
        if str(a.get("date", "")).startswith(date_str) and a.get("ai_summarized") is True
    )
    remaining_today = max(0, MAX_DAILY_GEMINI - already_ai_today)
    run_budget = min(MAX_PER_RUN, remaining_today)

    fresh_candidates = fetch_rss_items(limit_per_feed=8)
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
            notes = gemini_enrich(item, "")

        new_articles.append({
            "title": item["title"],
            "source": item["source"],
            "category": item["category"],
            "date": date_str,
            "time": time_str,
            "url": item["url"],
            **notes,
        })

    # Priority: AI-summarized FIRST (newest date first), then unsummarized (newest date first)
    combined = new_articles + existing_articles
    combined.sort(
        key=lambda a: (
            1 if (a.get("ai_summarized") is True or (str(a.get("summary") or "").strip() and len(str(a.get("summary") or "").strip()) > 30)) else 0,
            str(a.get("date") or "")[:10],
            str(a.get("time") or ""),
        ),
        reverse=True,
    )

    total_db = int(existing_data.get("total_db_articles") or 5932) + len(new_articles)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(
        json.dumps(
            {
                "exported_at": f"{date_str}T{time_str}",
                "gemini_cap_per_run": MAX_PER_RUN,
                "gemini_cap_daily": MAX_DAILY_GEMINI,
                "gemini_used_this_run": gemini_used,
                "gemini_used_today": already_ai_today + gemini_used,
                "total_db_articles": total_db,
                "articles": combined,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"Added {len(new_articles)} new articles (AI used this run: {gemini_used}/{run_budget}, today: {already_ai_today + gemini_used}/{MAX_DAILY_GEMINI}). Total: {total_db}.")

if __name__ == "__main__":
    main()