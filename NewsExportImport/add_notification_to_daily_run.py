from pathlib import Path

path = Path(r"E:\Python project for bot\NewsExportImport\run_all_news.bat")
text = path.read_text(encoding="utf-8", errors="ignore")

if "python notify_news_ready.py" not in text:
    if "python generate_pdf_from_sqlite.py" in text:
        text = text.replace(
            "python generate_pdf_from_sqlite.py",
            "python generate_pdf_from_sqlite.py\npython notify_news_ready.py"
        )
    elif "python clean_duplicate_news.py" in text:
        text = text.replace(
            "python clean_duplicate_news.py",
            "python clean_duplicate_news.py\npython notify_news_ready.py"
        )
    else:
        text += "\npython notify_news_ready.py\n"

path.write_text(text, encoding="utf-8")

print("Notification added to run_all_news.bat")



