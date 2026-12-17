from pathlib import Path

path = Path(r"E:\Python project for bot\NewsExportImport\newsbot.py")
text = path.read_text(encoding="utf-8")

start = text.find("def run_slot(")
end = text.find("def run_once(", start)

if start == -1:
    raise SystemExit("Could not find def run_slot(")

if end == -1:
    raise SystemExit("Could not find def run_once(")

new_run_slot = r'''def run_slot(slot: Dict, raw_articles: List[RawArticle], history: Dict[str, Dict], usage: Dict, dry_run: bool = False) -> int:
    print(f"Processing slot: {slot['label']} | Limit: {slot['limit']}")

    items = select_news_items(raw_articles, history, usage, desired_limit=slot["limit"])
    print(f"Selected news for slot {slot['id']}: {len(items)}")

    if not items:
        print(f"No fresh unique news for slot: {slot['label']}.")
        mark_slot_sent(usage, slot, 0)
        return 0

    plain_file = save_plain_output(items, slot_label=slot["label"])
    append_items_to_excel(items)

    setup_database()

    sqlite_saved_count = 0

    for item in items:
        saved = insert_news({
            "date": now_local().strftime("%Y-%m-%d"),
            "category": item.category,
            "title": item.title,
            "source": item.source,
            "link": item.link,
            "published": item.published.strftime("%Y-%m-%d %H:%M:%S") if item.published else "",
            "insight_heading": item.insight_heading,
            "insight_text": item.insight_text,
            "trade_impact": item.trade_impact,
            "sez_relevance": item.sez_relevance,
            "tap_relevance": item.tap_relevance,
            "hashtags": item.hashtags,
            "fingerprint": item.fingerprint,
            "gemini_used": "Yes" if item.gemini_used else "No",
        })

        if saved:
            sqlite_saved_count += 1

    print(f"SQLite records saved: {sqlite_saved_count}")

    if dry_run:
        print(f"Dry run only. Output saved to: {plain_file}")
        return len(items)

    update_history_and_usage(items, history, usage)
    mark_slot_sent(usage, slot, len(items))

    posted = post_to_teams_by_category(items, slot_label=slot["label"])

    if posted:
        print("Teams post completed.")
    else:
        print(f"Teams failed or skipped. Output saved to: {plain_file}")

    return len(items)


'''

text = text[:start] + new_run_slot + text[end:]

path.write_text(text, encoding="utf-8")

print("run_slot function repaired successfully.")



