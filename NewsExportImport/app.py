import os
import xml.etree.ElementTree as ET
from urllib.parse import quote
from flask import Flask, jsonify, render_template_string, request
import requests

app = Flask(__name__)

TABS = {
    "all": ("All News", "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"),
    "mepz": ("MEPZ & SEZ", "https://news.google.com/rss/search?q=MEPZ+OR+SEZ+export+India&hl=en-IN&gl=IN&ceid=IN:en"),
    "tn": ("Tamil Nadu", "https://news.google.com/rss/search?q=Tamil+Nadu+trade+OR+economy+OR+industry&hl=en-IN&gl=IN&ceid=IN:en"),
    "fta": ("FTA & Trade", "https://news.google.com/rss/search?q=India+trade+agreement+OR+FTA+OR+tariffs&hl=en-IN&gl=IN&ceid=IN:en"),
    "logistics": ("Logistics", "https://news.google.com/rss/search?q=India+port+shipping+logistics+exports&hl=en-IN&gl=IN&ceid=IN:en"),
}

HTML_PAGE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Trade & News Intelligence Dashboard</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", Arial, sans-serif;
      background: #f4f7fb;
      color: #162032;
    }
    header {
      background: linear-gradient(135deg, #0f294a, #1d5b96);
      color: #fff;
      padding: 24px 32px;
    }
    header h1 { margin: 0 0 6px; font-size: 24px; }
    header p { margin: 0; opacity: 0.9; font-size: 14px; }
    .container { max-width: 1080px; margin: 24px auto; padding: 0 20px; }
    .tabs { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 20px; }
    .tab {
      text-decoration: none;
      padding: 9px 16px;
      border-radius: 999px;
      background: #fff;
      color: #1d3557;
      border: 1px solid #d5dfec;
      font-weight: 600;
      font-size: 14px;
    }
    .tab.active {
      background: #1d5b96;
      color: #fff;
      border-color: #1d5b96;
    }
    .card {
      background: #fff;
      border: 1px solid #e2e8f0;
      border-radius: 12px;
      padding: 20px;
      margin-bottom: 20px;
      box-shadow: 0 2px 8px rgba(15, 41, 74, 0.04);
    }
    .card h2 { margin: 0 0 12px; font-size: 18px; color: #0f294a; }
    .badge {
      display: inline-block;
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
      background: #e6f4ea;
      color: #137333;
    }
    .badge.warn { background: #fef7e0; color: #b06000; }
    .news-item {
      padding: 12px 0;
      border-bottom: 1px solid #eef2f6;
    }
    .news-item:last-child { border-bottom: none; }
    .news-item a {
      color: #0f294a;
      font-weight: 600;
      text-decoration: none;
      font-size: 15px;
    }
    .news-item a:hover { text-decoration: underline; color: #1d5b96; }
    .meta { font-size: 12px; color: #5c6b7f; margin-top: 4px; }
    .summary-text { white-space: pre-line; line-height: 1.55; color: #243447; }
  </style>
</head>
<body>
  <header>
    <h1>News & Trade Intelligence Bot</h1>
    <p>
      Active Tab: <strong>{{ tab_label }}</strong> &nbsp;|&nbsp;
      Gemini API:
      {% if has_key %}
        <span class="badge">Configured</span>
      {% else %}
        <span class="badge warn">Not Configured</span>
      {% endif %}
    </p>
  </header>

  <div class="container">
    <nav class="tabs">
      {% for key, info in tabs.items() %}
        <a class="tab {% if key == active_tab %}active{% endif %}" href="/?tab={{ key }}">{{ info[0] }}</a>
      {% endfor %}
    </nav>

    {% if summary %}
      <div class="card">
        <h2>AI Briefing ({{ tab_label }})</h2>
        <div class="summary-text">{{ summary }}</div>
      </div>
    {% endif %}

    <div class="card">
      <h2>Latest Headlines ({{ items|length }})</h2>
      {% if items %}
        {% for item in items %}
          <div class="news-item">
            <a href="{{ item.link }}" target="_blank" rel="noopener noreferrer">{{ item.title }}</a>
            {% if item.pub_date %}
              <div class="meta">{{ item.pub_date }}</div>
            {% endif %}
          </div>
        {% endfor %}
      {% else %}
        <p>No headlines found for this tab right now.</p>
      {% endif %}
    </div>
  </div>
</body>
</html>
"""

def fetch_headlines(rss_url, limit=12):
    resp = requests.get(rss_url, timeout=10)
    resp.raise_for_status()
    root = ET.fromstring(resp.content)
    items = []
    for node in root.findall("./channel/item")[:limit]:
        items.append({
            "title": (node.findtext("title") or "No title").strip(),
            "link": (node.findtext("link") or "#").strip(),
            "pub_date": (node.findtext("pubDate") or "").strip(),
        })
    return items

def summarize_with_gemini(items, api_key, tab_label):
    if not api_key or not items:
        return None
    headlines_text = "\n".join(f"- {i['title']}" for i in items[:8])
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={quote(api_key)}"
    payload = {
        "contents": [{
            "parts": [{
                "text": f"Summarize these {tab_label} headlines into 4 concise bullet points for a trade/news briefing:\n{headlines_text}"
            }]
        }]
    }
    resp = requests.post(endpoint, json=payload, timeout=15)
    if not resp.ok:
        return f"Gemini summary unavailable (HTTP {resp.status_code}). Check that your API key is valid and has Gemini API access enabled."
    data = resp.json()
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError):
        return None

@app.route("/")
def home():
    active_tab = request.args.get("tab", "all").lower()
    if active_tab not in TABS:
        active_tab = "all"
    tab_label, rss_url = TABS[active_tab]
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    items = fetch_headlines(rss_url)
    summary = summarize_with_gemini(items, api_key, tab_label)
    return render_template_string(
        HTML_PAGE,
        tabs=TABS,
        active_tab=active_tab,
        tab_label=tab_label,
        items=items,
        summary=summary,
        has_key=bool(api_key),
    )

@app.route("/news")
def news_api():
    active_tab = request.args.get("tab", "all").lower()
    if active_tab not in TABS:
        active_tab = "all"
    _, rss_url = TABS[active_tab]
    items = fetch_headlines(rss_url)
    return jsonify({"tab": active_tab, "count": len(items), "items": items})

@app.route("/health")
def health():
    return jsonify({"status": "healthy", "has_gemini_key": bool(os.environ.get("GEMINI_API_KEY", "").strip())})