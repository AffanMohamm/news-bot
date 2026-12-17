import feedparser
import urllib.parse

queries = [
    "India UK FTA trade agreement when:3d",
    "Tamil Nadu investment manufacturing export when:3d",
    "India export import trade latest when:3d",
    "Kandla SEZ investment export news when:7d",
]

for q in queries:
    url = "https://news.google.com/rss/search?q=" + urllib.parse.quote_plus(q) + "&hl=en-IN&gl=IN&ceid=IN:en"
    feed = feedparser.parse(url)

    print("")
    print("=" * 70)
    print("QUERY:", q)
    print("FOUND:", len(feed.entries))

    for entry in feed.entries[:3]:
        print("-", entry.get("title", "NO TITLE"))
        print("  Date:", entry.get("published", "NO DATE"))
