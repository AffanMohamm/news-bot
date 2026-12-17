import os
import xml.etree.ElementTree as ET
from flask import Flask, jsonify, render_template_string
import requests

app = Flask(__name__)

HTML_PAGE = """
<!doctype html>
<html>
<head><title>News Bot</title></head>
<body>
  <h2>Live News Feed</h2>
  <p>Gemini API Key configured: {{ "Yes" if has_key else "No" }}</p>
  {% if summary %}
    <h3>AI Summary</h3>
    <p>{{ summary }}</p>
  {% endif %}
  <h3>Top Headlines</h3>
  <ul>
    {% for item in items %}
      <li><a href="{{ item.link }}" target="_blank">{{ item.title }}</a></li>
    {% endfor %}
  </ul>
</body>
</html>
"""

def fetch_headlines(limit=10):
    url = "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    root = ET.fromstring(resp.content)
    items = []
    for node in root.findall("./channel/item")[:limit]:
        title = node.findtext("title") or "No title"
        link = node.findtext("link") or "#"
        items.append({"title": title, "link": link})
    return items

def summarize_with_gemini(items, api_key):
    if not api_key or not items:
        return None
    headlines_text = "\n".join(f"- {i['title']}" for i in items[:8])
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    payload = {
        "contents": [{
            "parts": [{"text": f"Summarize these news headlines briefly in 4 bullet points:\n{headlines_text}"}]
        }]
    }
    resp = requests.post(endpoint, json=payload, timeout=15)
    if not resp.ok:
        return f"Gemini summary unavailable (HTTP {resp.status_code})."
    data = resp.json()
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError):
        return None

@app.route("/")
def home():
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    items = fetch_headlines()
    summary = summarize_with_gemini(items, api_key)
    return render_template_string(HTML_PAGE, items=items, summary=summary, has_key=bool(api_key))

@app.route("/news")
def news_api():
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    items = fetch_headlines()
    return jsonify({"has_gemini_key": bool(api_key), "count": len(items), "items": items})

@app.route("/health")
def health():
    return jsonify({"status": "healthy", "has_gemini_key": bool(os.environ.get("GEMINI_API_KEY", "").strip())})