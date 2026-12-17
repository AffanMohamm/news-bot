import os
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from urllib.parse import quote
from flask import Flask, jsonify, render_template_string, request
import requests

app = Flask(__name__)

DESKS = {
    "all": ("All Desks", "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"),
    "fta": ("FTA Desk", "https://news.google.com/rss/search?q=India+FTA+OR+free+trade+agreement+OR+tariffs&hl=en-IN&gl=IN&ceid=IN:en"),
    "mepz_tap": ("MEPZ / TAP Desk", "https://news.google.com/rss/search?q=MEPZ+OR+SEZ+OR+Tamil+Nadu+exports&hl=en-IN&gl=IN&ceid=IN:en"),
    "india": ("India Desk", "https://news.google.com/rss/search?q=India+export+import+commerce+trade&hl=en-IN&gl=IN&ceid=IN:en"),
    "sez_30": ("Central SEZ 30-Day Desk", "https://news.google.com/rss/search?q=Special+Economic+Zone+India+commerce+policy&hl=en-IN&gl=IN&ceid=IN:en"),
}

PORTAL_HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>MEPZ Trade Intelligence Portal</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", Arial, sans-serif;
      background: linear-gradient(135deg, #dcebf7 0%, #eef5fb 55%, #f7f3e8 100%);
      color: #0f243e;
      min-height: 100vh;
      padding: 24px 16px 48px;
    }
    .wrap { max-width: 1140px; margin: 0 auto; }
    .topbar {
      background: linear-gradient(90deg, #0b3564, #145388);
      color: #fff;
      border-radius: 14px;
      padding: 12px 20px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 13px;
      font-weight: 600;
      margin-bottom: 14px;
    }
    .hero-row {
      display: grid;
      grid-template-columns: 1fr 290px;
      gap: 16px;
      margin-bottom: 14px;
    }
    @media (max-width: 820px) {
      .hero-row { grid-template-columns: 1fr; }
    }
    .hero-main {
      background: linear-gradient(120deg, #ffffff 65%, #fbf3dc 100%);
      border-radius: 18px;
      padding: 24px 28px;
      box-shadow: 0 8px 24px rgba(11, 53, 100, 0.08);
      border: 1px solid rgba(11, 53, 100, 0.08);
    }
    .kicker {
      font-size: 11px;
      letter-spacing: 1.4px;
      text-transform: uppercase;
      color: #b47b16;
      font-weight: 700;
      margin-bottom: 8px;
    }
    .hero-main h1 {
      margin: 0 0 8px;
      font-size: 32px;
      color: #0b2545;
    }
    .hero-main p {
      margin: 0;
      color: #3a4f68;
      font-size: 14px;
      line-height: 1.5;
    }
    .desk-card {
      background: linear-gradient(145deg, #1b5e96, #092647);
      color: #fff;
      border-radius: 18px;
      padding: 22px;
      display: flex;
      flex-direction: column;
      justify-content: center;
      box-shadow: 0 8px 24px rgba(9, 38, 71, 0.16);
    }
    .desk-card .label { font-size: 18px; font-weight: 700; margin-bottom: 8px; }
    .desk-card .clock { font-size: 13px; color: #f6cf6b; font-weight: 600; }
    .ribbon {
      background: linear-gradient(90deg, #0d3b6e, #195b94);
      color: #fff;
      border-radius: 999px;
      padding: 11px 20px;
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.3px;
      margin-bottom: 16px;
      overflow-x: auto;
      white-space: nowrap;
    }
    .tabs {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 16px;
    }
    .tab-btn {
      text-decoration: none;
      padding: 8px 14px;
      border-radius: 999px;
      background: #ffffff;
      color: #0f2b4c;
      border: 1.5px solid #d4a13a;
      font-size: 13px;
      font-weight: 600;
    }
    .tab-btn.active {
      background: #0d3b6e;
      color: #ffffff;
      border-color: #0d3b6e;
    }
    .filter-bar {
      background: rgba(255, 255, 255, 0.9);
      border-radius: 14px;
      padding: 14px 18px;
      display: grid;
      grid-template-columns: 160px 1fr 1fr auto;
      gap: 12px;
      align-items: end;
      margin-bottom: 18px;
      border: 1px solid #d7e3ef;
    }
    @media (max-width: 780px) {
      .filter-bar { grid-template-columns: 1fr; }
    }
    .filter-bar label {
      display: block;
      font-size: 12px;
      font-weight: 700;
      color: #27405d;
      margin-bottom: 5px;
    }
    .filter-bar input, .filter-bar select, .filter-bar button {
      width: 100%;
      padding: 8px 10px;
      border-radius: 8px;
      border: 1px solid #c6d4e3;
      font-size: 13px;
      background: #fff;
      color: #0f243e;
    }
    .filter-bar button {
      background: #0d3b6e;
      color: #fff;
      border: none;
      font-weight: 600;
      cursor: pointer;
      padding: 9px 16px;
    }
    .panel {
      background: #ffffff;
      border-radius: 16px;
      padding: 20px 24px;
      margin-bottom: 16px;
      box-shadow: 0 4px 16px rgba(15, 36, 62, 0.06);
      border: 1px solid #e2ebf3;
    }
    .panel h2 {
      margin: 0 0 12px;
      font-size: 18px;
      color: #0b2545;
    }
    .status-pill {
      display: inline-block;
      padding: 2px 9px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 700;
      margin-left: 8px;
    }
    .ok { background: #e6f4ea; color: #137333; }
    .no { background: #fce8e6; color: #c5221f; }
    .summary { white-space: pre-line; line-height: 1.55; color: #22354c; font-size: 14px; }
    .article {
      padding: 12px 0;
      border-bottom: 1px solid #edf2f7;
    }
    .article:last-child { border-bottom: none; }
    .article a {
      color: #0b3564;
      font-weight: 600;
      text-decoration: none;
      font-size: 15px;
    }
    .article a:hover { text-decoration: underline; }
    .meta { font-size: 12px; color: #607288; margin-top: 4px; }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="topbar">
      <span>MEPZ - Madras Export Processing Zone</span>
      <span>Trade Intelligence Portal</span>
    </div>

    <div class="hero-row">
      <div class="hero-main">
        <div class="kicker">Trade Intelligence News Desk</div>
        <h1>MEPZ Trade Intelligence Portal</h1>
        <p>Daily export-import news, original newsbot categories, FTA desk, MEPZ/TAP desk, India desk and Central SEZ monitoring.</p>
      </div>
      <div class="desk-card">
        <div class="label">Daily News Desk</div>
        <div class="clock">{{ ist_now }}</div>
      </div>
    </div>

    <div class="ribbon">
      LIVE DESKS: Original 7 Categories &bull; FTA Desk &bull; MEPZ / TAP Desk &bull; India Desk &bull; Central SEZ 30-Day Desk &bull; PDF Report
    </div>

    <div class="tabs">
      {% for key, info in desks.items() %}
        <a class="tab-btn {% if key == active_desk %}active{% endif %}" href="/?desk={{ key }}&q={{ query|urlencode }}&source={{ source|urlencode }}">{{ info[0] }}</a>
      {% endfor %}
    </div>

    <form class="filter-bar" method="get" action="/">
      <div>
        <label for="q">Keyword Search</label>
        <input id="q" name="q" type="text" value="{{ query }}" placeholder="Search headline...">
      </div>
      <div>
        <label for="source">Source</label>
        <select id="source" name="source">
          <option value="All" {% if source == "All" %}selected{% endif %}>All</option>
          {% for src in sources %}
            <option value="{{ src }}" {% if source == src %}selected{% endif %}>{{ src }}</option>
          {% endfor %}
        </select>
      </div>
      <div>
        <label for="desk">Desk</label>
        <select id="desk" name="desk">
          {% for key, info in desks.items() %}
            <option value="{{ key }}" {% if key == active_desk %}selected{% endif %}>{{ info[0] }}</option>
          {% endfor %}
        </select>
      </div>
      <div>
        <button type="submit">Apply</button>
      </div>
    </form>

    <div class="panel">
      <h2>
        AI Desk Briefing ({{ desk_label }})
        {% if has_key %}
          <span class="status-pill ok">GEMINI_API_KEY Active</span>
        {% else %}
          <span class="status-pill no">GEMINI_API_KEY Missing</span>
        {% endif %}
      </h2>
      <div class="summary">{{ summary }}</div>
    </div>

    <div class="panel">
      <h2>Desk Headlines ({{ items|length }})</h2>
      {% if items %}
        {% for item in items %}
          <div class="article">
            <a href="{{ item.link }}" target="_blank" rel="noopener noreferrer">{{ item.title }}</a>
            <div class="meta">{{ item.source }}{% if item.pub_date %} &bull; {{ item.pub_date }}{% endif %}</div>
          </div>
        {% endfor %}
      {% else %}
        <p>No articles match your current filter.</p>
      {% endif %}
    </div>
  </div>
</body>
</html>
"""

def ist_timestamp():
    ist = timezone(timedelta(hours=5, minutes=30))
    return datetime.now(ist).strftime("%d %b %Y | %I:%M %p IST")

def fetch_desk_items(rss_url, limit=18):
    resp = requests.get(rss_url, timeout=10)
    resp.raise_for_status()
    root = ET.fromstring(resp.content)
    rows = []
    for node in root.findall("./channel/item")[:limit]:
        raw_title = (node.findtext("title") or "No title").strip()
        source_el = node.find("source")
        source_name = (source_el.text if source_el is not None and source_el.text else "").strip()
        if not source_name and " - " in raw_title:
            source_name = raw_title.rsplit(" - ", 1)[-1].strip()
        if not source_name:
            source_name = "Google News"
        rows.append({
            "title": raw_title,
            "link": (node.findtext("link") or "#").strip(),
            "source": source_name,
            "pub_date": (node.findtext("pubDate") or "").strip(),
        })
    return rows

def summarize_briefing(items, api_key, desk_label):
    if not api_key:
        return "Set GEMINI_API_KEY in Vercel Environment Variables and redeploy to generate AI briefings."
    if not items:
        return "No headlines available to summarize."
    headlines = "\n".join(f"- {i['title']}" for i in items[:8])
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={quote(api_key)}"
    payload = {
        "contents": [{
            "parts": [{
                "text": f"Provide 4 crisp trade/policy briefing bullets for {desk_label} based on these headlines:\n{headlines}"
            }]
        }]
    }
    resp = requests.post(url, json=payload, timeout=15)
    if not resp.ok:
        return f"Gemini summary unavailable (HTTP {resp.status_code}). Verify the API key is valid and has Gemini API enabled."
    data = resp.json()
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError):
        return "Gemini returned an unexpected response format."

@app.route("/")
def home():
    active_desk = request.args.get("desk", "all").lower()
    if active_desk not in DESKS:
        active_desk = "all"
    desk_label, rss_url = DESKS[active_desk]

    query = request.args.get("q", "").strip()
    source = request.args.get("source", "All").strip() or "All"

    all_items = fetch_desk_items(rss_url)
    sources = sorted({i["source"] for i in all_items if i["source"]})

    filtered = all_items
    if source != "All":
        filtered = [i for i in filtered if i["source"] == source]
    if query:
        q_low = query.lower()
        filtered = [i for i in filtered if q_low in i["title"].lower() or q_low in i["source"].lower()]

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    summary = summarize_briefing(filtered, api_key, desk_label)

    return render_template_string(
        PORTAL_HTML,
        desks=DESKS,
        active_desk=active_desk,
        desk_label=desk_label,
        ist_now=ist_timestamp(),
        query=query,
        source=source,
        sources=sources,
        items=filtered,
        summary=summary,
        has_key=bool(api_key),
    )

@app.route("/health")
def health():
    return jsonify({
        "status": "ok",
        "has_gemini_key": bool(os.environ.get("GEMINI_API_KEY", "").strip()),
        "ist_time": ist_timestamp(),
    })