from pathlib import Path

path = Path(r"E:\Python project for bot\NewsExportImport\desk_collector.py")
text = path.read_text(encoding="utf-8")

# Make freshness practical: last 72 hours, not only today's date.
text = text.replace("STRICT_TODAY_ONLY = True", "STRICT_TODAY_ONLY = False")
text = text.replace("MAX_AGE_HOURS = 30", "MAX_AGE_HOURS = 72")
text = text.replace("MAX_AGE_DAYS = 1", "MAX_AGE_DAYS = 3")
text = text.replace("MAX_AGE_DAYS = 3", "MAX_AGE_DAYS = 3")

# Add Google News freshness operator if not already added.
old = '''def google_news_rss(query):
    encoded = urllib.parse.quote_plus(query)
    return f"https://news.google.com/rss/search?q={encoded}&hl=en-IN&gl=IN&ceid=IN:en"
'''

new = '''def google_news_rss(query):
    # Keep results fresh. Google News understands when:3d in search query.
    if "when:" not in query.lower():
        query = query + " when:3d"

    encoded = urllib.parse.quote_plus(query)
    return f"https://news.google.com/rss/search?q={encoded}&hl=en-IN&gl=IN&ceid=IN:en"
'''

if old in text:
    text = text.replace(old, new)

path.write_text(text, encoding="utf-8")

print("desk_collector.py freshness repaired.")
print("Now it collects only recent news from the last 72 hours, not old months-old news.")
print("Duplicates will still be skipped.")



