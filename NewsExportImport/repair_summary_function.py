from pathlib import Path

path = Path(r"E:\Python project for bot\NewsExportImport\newsbot.py")
text = path.read_text(encoding="utf-8")

start = text.find("def get_summary_for_article(")
end = text.find("def convert_article_to_item(", start)

if start == -1:
    raise SystemExit("Could not find def get_summary_for_article(")

if end == -1:
    raise SystemExit("Could not find def convert_article_to_item(")

new_function = r'''def get_summary_for_article(article: RawArticle, category: str, usage: Dict, cache: Dict[str, Dict]) -> Optional[SummaryParts]:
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


'''

text = text[:start] + new_function + text[end:]

path.write_text(text, encoding="utf-8")

print("get_summary_for_article function repaired successfully.")



