$NewsBot = "E:\Python project for bot\NewsExportImport"
$Dashboard = "E:\Python project for bot\MEPZDashboard"
$Python = "E:\Python\Python314\python.exe"
$AutoDir = "C:\MEPZ_Auto"

New-Item -ItemType Directory -Path $AutoDir -Force | Out-Null
New-Item -ItemType Directory -Path "$NewsBot\logs" -Force | Out-Null
New-Item -ItemType Directory -Path "$NewsBot\NewsBotOutput" -Force | Out-Null
New-Item -ItemType Directory -Path "$NewsBot\slot_state" -Force | Out-Null

Write-Host "Stopping old watcher processes if any..."
Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -like "*website_newsbot_watcher.py*" -or
    $_.CommandLine -like "*news_slot_watcher.py*" -or
    $_.CommandLine -like "*mepz_newsbot_timer.ps1*"
} | ForEach-Object {
    Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
}

# ------------------------------------------------------------
# 1. Clean professional Teams notification
# ------------------------------------------------------------
$NotifyCode = @'
from pathlib import Path
from datetime import datetime
import sqlite3
import requests

BASE = Path(r"E:\Python project for bot\NewsExportImport")
DB_PATH = BASE / "data" / "trade_news.db"
PDF_DIR = BASE / "NewsBotOutput"
WEBHOOK_FILE = BASE / "teams_webhook.txt"
DASHBOARD_LINK_FILE = BASE / "dashboard_link.txt"
DUP_LOG = BASE / "pdf_duplicate_removed_log.txt"


def read_text(path, default=""):
    try:
        if path.exists():
            return path.read_text(encoding="utf-8", errors="ignore").strip()
    except Exception:
        pass
    return default


def latest_pdf():
    try:
        files = list(PDF_DIR.glob("*.pdf"))
        if not files:
            return None
        return max(files, key=lambda p: p.stat().st_mtime)
    except Exception:
        return None


def count_today_articles():
    if not DB_PATH.exists():
        return "Not available"

    today = datetime.now().strftime("%Y-%m-%d")

    try:
        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row

        columns = [r["name"] for r in conn.execute("PRAGMA table_info(articles)").fetchall()]
        date_cols = [
            c for c in columns
            if c.lower() in ["date", "published", "published_at", "published_date", "created_at", "saved_at", "timestamp", "run_date"]
        ]

        if date_cols:
            where = " OR ".join([f"{c} LIKE ?" for c in date_cols])
            params = [f"%{today}%" for _ in date_cols]
            row = conn.execute(f"SELECT COUNT(*) AS c FROM articles WHERE {where}", params).fetchone()
        else:
            row = conn.execute("SELECT COUNT(*) AS c FROM articles").fetchone()

        conn.close()
        return row["c"]
    except Exception:
        return "Not available"


def quality_summary():
    if not DUP_LOG.exists():
        return "PDF quality log not available."

    try:
        text = DUP_LOG.read_text(encoding="utf-8", errors="ignore")
        selected = "Selected complete unique news count: Not available"
        duplicates = 0
        incomplete = 0

        for line in text.splitlines():
            if line.startswith("Selected complete unique news count"):
                selected = line.strip()
            elif "| Reason:" in line and "missing" in line.lower():
                incomplete += 1
            elif "| Reason:" in line:
                duplicates += 1

        return f"{selected}\nDuplicate/repetitive stories removed: {duplicates}\nIncomplete/title-only items skipped: {incomplete}"

    except Exception:
        return "PDF quality summary not available."


def current_slot():
    hour = datetime.now().hour
    if 8 <= hour < 12:
        return "Morning Slot"
    if 15 <= hour < 16:
        return "Afternoon Slot"
    return "Manual / Off-slot Run"


def main():
    webhook = read_text(WEBHOOK_FILE)
    if not webhook:
        print("Teams webhook missing.")
        return

    dashboard = read_text(DASHBOARD_LINK_FILE, "http://localhost:8501")
    pdf = latest_pdf()

    now_text = datetime.now().strftime("%d %B %Y, %I:%M %p")
    pdf_name = pdf.name if pdf else "PDF report not available"
    pdf_location = str(PDF_DIR)

    message = f"""MEPZ Trade Intelligence Update

The MEPZ Trade Intelligence update has been generated successfully.

Date and Time: {now_text}
Run Slot: {current_slot()}
Database Records for Today: {count_today_articles()}
Latest PDF Report: {pdf_name}

Quality Control Summary:
{quality_summary()}

Dashboard Link:
{dashboard}

Local PDF Folder:
{pdf_location}

This is an automated official update from the MEPZ Trade Intelligence News Bot."""

    try:
        response = requests.post(webhook, json={"text": message}, timeout=30)
        print("Teams response status:", response.status_code)
        if response.status_code >= 300:
            print(response.text[:1000])
        else:
            print("Formal Teams notification sent successfully.")
    except Exception as e:
        print("Teams notification failed:", e)


if __name__ == "__main__":
    main()
'@

Set-Content -Path "$NewsBot\notify_news_ready.py" -Value $NotifyCode -Encoding UTF8

# ------------------------------------------------------------
# 2. Clean local PDF generator
# ------------------------------------------------------------
$PdfCode = @'
from pathlib import Path
from datetime import datetime
import sqlite3
import argparse
import re
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether

DB_PATH = Path(r"E:\Python project for bot\NewsExportImport\data\trade_news.db")
OUTPUT_DIR = Path(r"E:\Python project for bot\NewsExportImport\NewsBotOutput")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

NAVY = colors.HexColor("#12355B")
GOLD = colors.HexColor("#d9a441")
LINK_BLUE = colors.HexColor("#006699")

CATEGORY_ORDER = [
    "TRADE UPDATES",
    "LOGISTICS & INDUSTRIAL",
    "MANUFACTURING & INDUSTRY",
    "POLICY & COMPLIANCE",
    "ECONOMY & FINANCE",
    "SEZ UPDATES",
    "GLOBAL & EMERGING TRADE",
]


def clean(value):
    if value is None:
        return ""
    value = str(value)
    replacements = {
        "Ã¢â€“": "",
        "â– ": "",
        "Ã¢â‚¬â„¢": "'",
        "Ã¢â‚¬Ëœ": "'",
        "Ã¢â‚¬Å“": '"',
        "Ã¢â‚¬Â": '"',
        "Ã¢â‚¬â€œ": "-",
        "Ã¢â‚¬â€": "-",
        "â€“": "-",
        "â€”": "-",
        "â€œ": '"',
        "â€": '"',
        "â€˜": "'",
        "â€™": "'",
        "\u00a0": " ",
    }
    for old, new in replacements.items():
        value = value.replace(old, new)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def safe(value):
    return escape(clean(value))


def short_text(value, max_chars=520):
    value = clean(value)
    if len(value) <= max_chars:
        return value
    return value[:max_chars].rsplit(" ", 1)[0] + "..."


def pick(row, columns, names):
    for name in names:
        if name in columns:
            return clean(row[name])
    return ""


def normalize_category(value):
    value = clean(value).upper()
    if "LOGISTICS" in value:
        return "LOGISTICS & INDUSTRIAL"
    if "MANUFACTURING" in value:
        return "MANUFACTURING & INDUSTRY"
    if "POLICY" in value or "COMPLIANCE" in value:
        return "POLICY & COMPLIANCE"
    if "ECONOMY" in value or "FINANCE" in value:
        return "ECONOMY & FINANCE"
    if "SEZ" in value:
        return "SEZ UPDATES"
    if "GLOBAL" in value or "EMERGING" in value:
        return "GLOBAL & EMERGING TRADE"
    if "TRADE" in value:
        return "TRADE UPDATES"
    return value if value else "TRADE UPDATES"


def duplicate_normalize(value):
    value = clean(value).lower()
    value = value.replace("u.k.", "uk").replace("u.s.", "us").replace("e.u.", "eu")
    value = value.replace("&", " and ")
    value = re.sub(r"https?://\S+", " ", value)
    value = re.sub(r"[^a-z0-9 ]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def canonical_url(value):
    value = clean(value).lower()
    if not value:
        return ""
    value = value.split("#")[0].split("?")[0]
    value = value.replace("https://", "").replace("http://", "").replace("www.", "")
    return value.rstrip("/")


def strip_source_suffix(title, source):
    title = clean(title)
    source = clean(source)
    if source and title.lower().endswith((" - " + source).lower()):
        title = title[:-(len(source) + 3)].strip()
    return title


def important_words(value):
    value = duplicate_normalize(value)
    stop = {
        "the", "and", "for", "with", "from", "this", "that", "into", "will",
        "news", "says", "said", "india", "indian", "trade", "export", "exports",
        "import", "imports", "business", "market", "markets", "global", "new",
        "latest", "update", "updates", "mepz", "sez", "tap", "region",
        "government", "minister", "agreement", "deal", "pact", "fta", "free",
        "economic", "economy", "policy", "source", "today", "comes", "come",
        "financial", "express", "times", "india"
    }
    return {w for w in value.split() if len(w) >= 4 and w not in stop}


def best_summary(row, columns, title):
    candidates = [
        pick(row, columns, ["summary"]),
        pick(row, columns, ["gemini_summary"]),
        pick(row, columns, ["short_summary"]),
        pick(row, columns, ["ai_summary"]),
        pick(row, columns, ["description"]),
        pick(row, columns, ["content"]),
    ]
    title_norm = duplicate_normalize(title)
    for item in candidates:
        item = clean(item)
        item_norm = duplicate_normalize(item)
        if len(item_norm) < 60:
            continue
        if item_norm == title_norm:
            continue
        if item_norm in title_norm or title_norm in item_norm:
            continue
        return item
    return ""


def complete_sections(row, columns):
    title = pick(row, columns, ["title", "headline", "name"])
    summary = best_summary(row, columns, title)
    trade = pick(row, columns, ["trade_impact", "impact"])
    sez = pick(row, columns, ["sez_relevance", "industrial_relevance"])
    tap = pick(row, columns, ["tap_relevance", "region_relevance"])

    if not summary:
        return False, "missing proper summary"
    if len(duplicate_normalize(trade)) < 50:
        return False, "missing Trade / Economic Impact"
    if len(duplicate_normalize(sez)) < 50:
        return False, "missing SEZ / Industrial Relevance"
    if len(duplicate_normalize(tap)) < 50:
        return False, "missing TAP Region/Relevance"

    return True, ""


def story_family(row, columns):
    title = pick(row, columns, ["title", "headline", "name"])
    source = pick(row, columns, ["source", "publisher", "source_name"])
    summary = best_summary(row, columns, title)
    category = pick(row, columns, ["category", "news_category", "desk", "section"])
    hashtags = pick(row, columns, ["hashtags", "tags"])
    title = strip_source_suffix(title, source)

    text = duplicate_normalize(" ".join([title, summary, category, hashtags]))

    has_fta = "fta" in text or "free trade agreement" in text or "trade agreement" in text or "trade deal" in text or "trade pact" in text or "ceta" in text

    if has_fta and ("india uk" in text or "uk india" in text or "ceta" in text or "britain" in text or "british" in text):
        return "ONE_ONLY_INDIA_UK_FTA_CETA"
    if has_fta and ("india eu" in text or "eu india" in text or "european union" in text or "euratex" in text):
        return "ONE_ONLY_INDIA_EU_FTA"
    if has_fta and ("india new zealand" in text or "new zealand india" in text or "luxon" in text):
        return "ONE_ONLY_INDIA_NEW_ZEALAND_FTA"
    if "dgft" in text and ("certificate" in text or "origin" in text or "coo" in text):
        return "ONE_ONLY_DGFT_CERTIFICATE_OF_ORIGIN"
    if "forced labour" in text or "forced labor" in text:
        return "ONE_ONLY_FORCED_LABOUR_IMPORT_POLICY"
    if "niryat disha" in text:
        return "ONE_ONLY_NIRYAT_DISHA_EXPORT_BRANDING"
    if "polymatech" in text or "semiconductor sez" in text:
        return "ONE_ONLY_SEMICONDUCTOR_SEZ"

    return ""


def is_duplicate(row, columns, seen):
    title = pick(row, columns, ["title", "headline", "name"])
    source = pick(row, columns, ["source", "publisher", "source_name"])
    summary = best_summary(row, columns, title)
    category = pick(row, columns, ["category", "news_category", "desk", "section"])
    hashtags = pick(row, columns, ["hashtags", "tags"])

    title = strip_source_suffix(title, source)
    url = canonical_url(pick(row, columns, ["url", "link", "source_url"]))
    family = story_family(row, columns)
    title_words = important_words(title)
    content_words = important_words(" ".join([title, summary, category, hashtags]))

    for old in seen:
        if url and old["url"] and url == old["url"]:
            return True, "same URL"
        if family and old["family"] and family == old["family"]:
            return True, "same story family: " + family

        if title_words and old["title_words"]:
            overlap = len(title_words.intersection(old["title_words"]))
            smaller = min(len(title_words), len(old["title_words"]))
            if smaller and overlap >= 4 and overlap / smaller >= 0.55:
                return True, "similar headline"

        if content_words and old["content_words"]:
            overlap = len(content_words.intersection(old["content_words"]))
            smaller = min(len(content_words), len(old["content_words"]))
            if smaller and overlap >= 7 and overlap / smaller >= 0.45:
                return True, "similar content"

    return False, ""


def seen_item(row, columns):
    title = pick(row, columns, ["title", "headline", "name"])
    source = pick(row, columns, ["source", "publisher", "source_name"])
    summary = best_summary(row, columns, title)
    category = pick(row, columns, ["category", "news_category", "desk", "section"])
    hashtags = pick(row, columns, ["hashtags", "tags"])
    title = strip_source_suffix(title, source)

    return {
        "url": canonical_url(pick(row, columns, ["url", "link", "source_url"])),
        "family": story_family(row, columns),
        "title_words": important_words(title),
        "content_words": important_words(" ".join([title, summary, category, hashtags])),
    }


def quality_score(row, columns):
    title = pick(row, columns, ["title", "headline", "name"])
    score = 0
    if title:
        score += 2
    if pick(row, columns, ["source", "publisher", "source_name"]):
        score += 1
    if pick(row, columns, ["url", "link", "source_url"]):
        score += 1
    if best_summary(row, columns, title):
        score += 5
    if pick(row, columns, ["trade_impact", "impact"]):
        score += 4
    if pick(row, columns, ["sez_relevance", "industrial_relevance"]):
        score += 4
    if pick(row, columns, ["tap_relevance", "region_relevance"]):
        score += 4
    return score


def row_value(row, key):
    try:
        return row[key]
    except Exception:
        return 0


def fetch_articles(limit=30):
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row

    columns = [r["name"] for r in conn.execute("PRAGMA table_info(articles)").fetchall()]
    today1 = datetime.now().strftime("%Y-%m-%d")
    today2 = datetime.now().strftime("%d-%m-%Y")

    date_cols = [
        c for c in columns
        if c.lower() in ["date", "published", "published_at", "published_date", "created_at", "saved_at", "timestamp", "run_date"]
    ]

    rows = []
    if date_cols:
        where = " OR ".join([f"{c} LIKE ?" for c in date_cols])
        try:
            rows = conn.execute(
                f"SELECT rowid AS _rowid, * FROM articles WHERE {where} ORDER BY rowid DESC LIMIT 700",
                [f"%{today1}%" for _ in date_cols],
            ).fetchall()
        except Exception:
            rows = []

        if not rows:
            try:
                rows = conn.execute(
                    f"SELECT rowid AS _rowid, * FROM articles WHERE {where} ORDER BY rowid DESC LIMIT 700",
                    [f"%{today2}%" for _ in date_cols],
                ).fetchall()
            except Exception:
                rows = []

    if not rows:
        rows = conn.execute("SELECT rowid AS _rowid, * FROM articles ORDER BY rowid DESC LIMIT 700").fetchall()

    conn.close()

    rows = sorted(rows, key=lambda r: (quality_score(r, columns), row_value(r, "_rowid")), reverse=True)

    selected = []
    seen = []
    duplicates = []
    incomplete = []

    for row in rows:
        title = pick(row, columns, ["title", "headline", "name"])
        if not clean(title):
            continue

        complete, reason = complete_sections(row, columns)
        if not complete:
            incomplete.append(f"{title} | Reason: {reason}")
            continue

        dup, reason = is_duplicate(row, columns, seen)
        if dup:
            duplicates.append(f"{title} | Reason: {reason}")
            continue

        selected.append(row)
        seen.append(seen_item(row, columns))

        if len(selected) >= limit:
            break

    log_path = Path(r"E:\Python project for bot\NewsExportImport\pdf_duplicate_removed_log.txt")
    with open(log_path, "w", encoding="utf-8") as f:
        f.write("PDF complete-news-only and duplicate removal log\n")
        f.write("Rule 1: Include only complete news with Summary, Trade Impact, SEZ Relevance and TAP Relevance.\n")
        f.write("Rule 2: Remove same URL, similar headline, similar content and same story family.\n")
        f.write("Rule 3: Do not force 30 items if clean complete unique news are fewer.\n\n")
        f.write(f"Selected complete unique news count: {len(selected)}\n\n")

        f.write("Duplicate / repetitive stories removed:\n")
        if duplicates:
            for item in duplicates:
                f.write("- " + item + "\n")
        else:
            f.write("No duplicate removed.\n")

        f.write("\nIncomplete / title-only news skipped:\n")
        if incomplete:
            for item in incomplete[:250]:
                f.write("- " + item + "\n")
        else:
            f.write("No incomplete news skipped.\n")

    return selected, columns


def add_header_footer(canvas, doc):
    width, height = A4
    canvas.saveState()

    canvas.setStrokeColor(NAVY)
    canvas.setLineWidth(2)
    canvas.rect(0.28 * inch, 0.28 * inch, width - 0.56 * inch, height - 0.56 * inch)

    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(0.7)
    canvas.rect(0.36 * inch, 0.36 * inch, width - 0.72 * inch, height - 0.72 * inch)

    canvas.setFillColor(NAVY)
    canvas.rect(0.28 * inch, height - 0.60 * inch, width - 0.56 * inch, 0.30 * inch, fill=1, stroke=0)

    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 7.5)
    canvas.drawCentredString(width / 2, height - 0.48 * inch, "MEPZ DAILY TRADE INTELLIGENCE")

    canvas.setFillColor(colors.grey)
    canvas.setFont("Helvetica", 6.5)
    canvas.drawCentredString(width / 2, 0.18 * inch, "Generated by MEPZ Trade Intelligence News Bot")

    canvas.restoreState()


def style(name, font, size, leading, color, **kwargs):
    return ParagraphStyle(
        name,
        fontName=font,
        fontSize=size,
        leading=leading,
        textColor=color,
        wordWrap="CJK",
        splitLongWords=1,
        **kwargs,
    )


def create_pdf(slot="evening"):
    rows, columns = fetch_articles(limit=30)

    today = datetime.now().strftime("%Y-%m-%d")
    display_date = datetime.now().strftime("%d %B %Y")
    pdf_path = OUTPUT_DIR / f"Trade_News_{today}.pdf"

    title_style = style("Title", "Helvetica-Bold", 20, 24, NAVY, alignment=1, spaceAfter=8)
    center_style = style("Center", "Helvetica", 10, 13, colors.black, alignment=1, spaceAfter=8)
    note_style = style("Note", "Helvetica", 9, 12, colors.black, borderColor=GOLD, borderWidth=0.7, borderPadding=7, backColor=colors.white, spaceAfter=10)
    category_style = style("Category", "Helvetica-Bold", 14, 18, colors.white, backColor=NAVY, borderPadding=7, spaceBefore=8, spaceAfter=8)
    news_title_style = style("NewsTitle", "Helvetica-Bold", 10.2, 13, NAVY, spaceAfter=5)
    meta_style = style("Meta", "Helvetica", 8.5, 10.5, colors.black, spaceAfter=4)
    hashtags_style = style("Hashtags", "Helvetica-Bold", 8.5, 10.5, colors.black, spaceAfter=5)
    subhead_style = style("Subhead", "Helvetica-Bold", 9.5, 12, NAVY, spaceBefore=4, spaceAfter=3)
    body_style = style("Body", "Helvetica", 9, 12, colors.black, spaceAfter=5)
    link_style = style("Link", "Helvetica-Bold", 8.5, 10.5, LINK_BLUE, spaceAfter=10)

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.45 * inch,
    )

    story = []

    story.append(Paragraph("Daily Trade Intelligence News", title_style))
    story.append(Paragraph(f"News Date: {safe(display_date)}", center_style))
    story.append(Paragraph(
        safe(f"End-of-day compilation of news already shared through the Trade Intelligence Bot. Total news items: {len(rows)}."),
        note_style,
    ))

    grouped = {}
    for row in rows:
        category = normalize_category(pick(row, columns, ["category", "news_category", "desk", "section"]))
        grouped.setdefault(category, []).append(row)

    ordered = [c for c in CATEGORY_ORDER if c in grouped] + [c for c in grouped if c not in CATEGORY_ORDER]

    for category in ordered:
        story.append(Paragraph(safe(category), category_style))

        for i, row in enumerate(grouped[category], start=1):
            title = pick(row, columns, ["title", "headline", "name"]) or "Untitled News"
            source = pick(row, columns, ["source", "publisher", "source_name"]) or "Not specified"
            title = strip_source_suffix(title, source)
            published = pick(row, columns, ["published", "published_at", "published_date", "date", "created_at", "saved_at"])
            hashtags = pick(row, columns, ["hashtags", "tags"]) or "#MEPZ #TradeIntelligence"
            summary = best_summary(row, columns, title)
            trade = pick(row, columns, ["trade_impact", "impact"])
            sez = pick(row, columns, ["sez_relevance", "industrial_relevance"])
            tap = pick(row, columns, ["tap_relevance", "region_relevance"])
            url = pick(row, columns, ["url", "link", "source_url"])

            block = []
            block.append(Paragraph(safe(f"{i}. {title}"), news_title_style))
            block.append(Paragraph(safe(f"Source: {source}"), meta_style))

            if published:
                block.append(Paragraph(safe(f"Published: {published}"), meta_style))

            block.append(Paragraph(safe(f"Tags: {hashtags}"), hashtags_style))

            block.append(Paragraph(safe(short_text(summary, 520)), body_style))

            block.append(Paragraph("Trade / Economic Impact", subhead_style))
            block.append(Paragraph(safe(short_text(trade, 300)), body_style))

            block.append(Paragraph("SEZ / Industrial Relevance", subhead_style))
            block.append(Paragraph(safe(short_text(sez, 300)), body_style))

            block.append(Paragraph("TAP Region/Relevance", subhead_style))
            block.append(Paragraph(safe(short_text(tap, 300)), body_style))

            if url:
                safe_url = clean(url).replace("&", "&amp;").replace("<", "").replace(">", "")
                block.append(Paragraph(f'<link href="{safe_url}">Source Link: Click here to open source</link>', link_style))
            else:
                block.append(Paragraph("Source Link: Not available", link_style))

            block.append(Spacer(1, 8))
            story.append(KeepTogether(block))

    doc.build(story, onFirstPage=add_header_footer, onLaterPages=add_header_footer)

    print("PDF created successfully:")
    print(pdf_path)
    return pdf_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--slot", default="evening")
    args = parser.parse_args()
    create_pdf(slot=args.slot)


if __name__ == "__main__":
    main()
'@

Set-Content -Path "$NewsBot\generate_local_pdf_from_db.py" -Value $PdfCode -Encoding UTF8

# ------------------------------------------------------------
# 3. Timer linked with website start
# ------------------------------------------------------------
$TimerCode = @'
param(
    [switch]$Once
)

$Base = "E:\Python project for bot\NewsExportImport"
$Python = "E:\Python\Python314\python.exe"
$LogDir = Join-Path $Base "logs"
$StateDir = Join-Path $Base "slot_state"
$LockFile = Join-Path $Base "newsbot_running.lock"

New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
New-Item -ItemType Directory -Path $StateDir -Force | Out-Null

$TimerLog = Join-Path $LogDir "mepz_newsbot_timer.log"

function Write-Log($Msg) {
    Add-Content -Path $TimerLog -Value "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $Msg" -Encoding UTF8
}

function In-Window($Slot) {
    $h = (Get-Date).Hour
    if ($Slot -eq "morning") { return ($h -ge 8 -and $h -lt 12) }
    if ($Slot -eq "afternoon") { return ($h -ge 15 -and $h -lt 16) }
    return $false
}

function Done-Today($Slot) {
    $today = Get-Date -Format "yyyy-MM-dd"
    return Test-Path (Join-Path $StateDir "$Slot`_$today.done")
}

function Mark-Done($Slot) {
    $today = Get-Date -Format "yyyy-MM-dd"
    Set-Content -Path (Join-Path $StateDir "$Slot`_$today.done") -Value "$Slot completed at $(Get-Date)" -Encoding UTF8
}

function Run-Step($Name, $Args, $RunLog) {
    Write-Log "Running $Name"
    & $Python @Args 2>&1 | ForEach-Object {
        Add-Content -Path $RunLog -Value $_ -Encoding UTF8
    }
    Write-Log "Finished $Name with exit code $LASTEXITCODE"
}

function Run-Slot($Slot) {
    if (!(In-Window $Slot)) { return }
    if (Done-Today $Slot) { return }

    Set-Location $Base

    if (Test-Path $LockFile) {
        $age = (Get-Date) - (Get-Item $LockFile).LastWriteTime
        if ($age.TotalHours -gt 3) {
            Remove-Item $LockFile -Force -ErrorAction SilentlyContinue
        } else {
            Write-Log "$Slot skipped because another run is active."
            return
        }
    }

    Set-Content -Path $LockFile -Value "$Slot started at $(Get-Date)" -Encoding UTF8

    $today = Get-Date -Format "yyyy-MM-dd"
    $RunLog = Join-Path $LogDir "$Slot`_website_timer_$today.log"

    try {
        Add-Content -Path $RunLog -Value "========================================" -Encoding UTF8
        Add-Content -Path $RunLog -Value "MEPZ $Slot run started at $(Get-Date)" -Encoding UTF8

        Run-Step "newsbot.py" @("newsbot.py", "--once") $RunLog
        Run-Step "desk_collector.py" @("desk_collector.py") $RunLog
        Run-Step "central_sez_month_collector.py" @("central_sez_month_collector.py") $RunLog
        Run-Step "official_central_sez_site_collector.py" @("official_central_sez_site_collector.py") $RunLog
        Run-Step "clean_duplicate_news.py" @("clean_duplicate_news.py") $RunLog

        if ($Slot -eq "morning") {
            Run-Step "generate_local_pdf_from_db.py morning" @("generate_local_pdf_from_db.py", "--slot", "morning") $RunLog
        } else {
            Run-Step "generate_local_pdf_from_db.py evening" @("generate_local_pdf_from_db.py", "--slot", "evening") $RunLog
        }

        Run-Step "notify_news_ready.py" @("notify_news_ready.py") $RunLog

        Mark-Done $Slot
        Write-Log "$Slot completed."
    }
    finally {
        Remove-Item $LockFile -Force -ErrorAction SilentlyContinue
    }
}

Write-Log "MEPZ newsbot timer started. Morning: 8 AM-12 Noon. Afternoon: 3 PM-4 PM."

while ($true) {
    Run-Slot "morning"
    Run-Slot "afternoon"

    if ($Once) { break }

    Start-Sleep -Seconds 300
}
'@

Set-Content -Path "$AutoDir\mepz_newsbot_timer.ps1" -Value $TimerCode -Encoding UTF8

# ------------------------------------------------------------
# 4. Full website starter: starts timer + Streamlit website
# ------------------------------------------------------------
$StarterCode = @'
$TimerScript = "C:\MEPZ_Auto\mepz_newsbot_timer.ps1"
$Python = "E:\Python\Python314\python.exe"
$DashboardDir = "E:\Python project for bot\MEPZDashboard"

$timerRunning = Get-CimInstance Win32_Process | Where-Object {
    $_.CommandLine -like "*mepz_newsbot_timer.ps1*"
}

if (-not $timerRunning) {
    Start-Process -FilePath "powershell.exe" -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$TimerScript`"" -WindowStyle Hidden
}

Set-Location $DashboardDir
& $Python -m streamlit run dashboard.py --server.address 0.0.0.0 --server.port 8501
'@

Set-Content -Path "$AutoDir\start_mepz_full_system.ps1" -Value $StarterCode -Encoding UTF8

$VbsCode = @'
Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -File ""C:\MEPZ_Auto\start_mepz_full_system.ps1""", 0, False
'@

Set-Content -Path "$AutoDir\start_mepz_full_system_hidden.vbs" -Value $VbsCode -Encoding ASCII

# ------------------------------------------------------------
# 5. Patch dashboard UI: remove floating search/right white block and make PDF one-click
# ------------------------------------------------------------
$DashboardPatch = @'
from pathlib import Path
import re

path = Path(r"E:\Python project for bot\MEPZDashboard\dashboard.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_final_ui_pdf_fix.py")
backup.write_text(text, encoding="utf-8")

# Remove floating tool call
text = text.replace("render_floating_tools()", "# render_floating_tools() removed by final repair")

css = r'''
# ---------- MEPZ final UI cleanup ----------
st.markdown("""
<style>
/* Hide old floating search / right white floating panel */
.mepz-floating-search,
.floating-search,
.floating-tools,
#floating-search,
#floating-tools {
    display: none !important;
    visibility: hidden !important;
}

/* Hide fixed right white blocks created by old UI */
div[style*="position: fixed"][style*="right"] {
    display: none !important;
}

/* Keep selectbox/dropdown text readable on mobile */
div[data-baseweb="select"] > div,
div[data-baseweb="select"] span,
div[data-baseweb="select"] input,
div[role="option"],
div[role="option"] span {
    color: #12355B !important;
    -webkit-text-fill-color: #12355B !important;
    font-weight: 700 !important;
}

div[data-baseweb="select"] > div {
    background: #ffffff !important;
    border: 1.5px solid #d9a441 !important;
    border-radius: 12px !important;
}
</style>
""", unsafe_allow_html=True)
# ---------- End MEPZ final UI cleanup ----------
'''

if "MEPZ final UI cleanup" not in text:
    marker = "import streamlit as st"
    if marker in text:
        text = text.replace(marker, marker + "\n\n" + css, 1)

# Force stable PDF generator path
text = re.sub(
    r'PDF_GENERATOR_FILE\s*=\s*Path\([\s\S]*?\)',
    'PDF_GENERATOR_FILE = Path(r"D:\\Python project for bot\\NewsExportImport\\generate_local_pdf_from_db.py")',
    text,
    count=1,
)

def replace_function(source, function_name, new_code):
    start = source.find(f"def {function_name}(")
    if start == -1:
        return source
    next_def = source.find("\ndef ", start + 1)
    if next_def == -1:
        next_def = len(source)
    return source[:start] + new_code.strip() + "\n\n" + source[next_def:]

latest_pdf_code = r'''
def latest_pdf_file():
    from pathlib import Path
    import subprocess
    from datetime import datetime

    try:
        PDF_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        today = datetime.now().strftime("%Y-%m-%d")
        expected = PDF_OUTPUT_DIR / f"Trade_News_{today}.pdf"

        if not expected.exists():
            subprocess.run(
                [r"E:\Python\Python314\python.exe", r"E:\Python project for bot\NewsExportImport\generate_local_pdf_from_db.py", "--slot", "evening"],
                cwd=r"E:\Python project for bot\NewsExportImport",
                capture_output=True,
                text=True,
            )

        if expected.exists():
            return expected

        files = list(PDF_OUTPUT_DIR.glob("*.pdf"))
        if not files:
            return None

        return max(files, key=lambda p: p.stat().st_mtime)
    except Exception:
        return None
'''

run_pdf_code = r'''
def run_pdf_generator():
    import subprocess
    import os

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    result = subprocess.run(
        [r"E:\Python\Python314\python.exe", r"E:\Python project for bot\NewsExportImport\generate_local_pdf_from_db.py", "--slot", "evening"],
        cwd=r"E:\Python project for bot\NewsExportImport",
        capture_output=True,
        text=True,
        env=env,
    )

    output = (result.stdout or "") + "\n" + (result.stderr or "")
    return result.returncode == 0, output
'''

text = replace_function(text, "latest_pdf_file", latest_pdf_code)
text = replace_function(text, "run_pdf_generator", run_pdf_code)

# Replace PDF tab block if it is the last tab block
if "with tab_pdf:" in text:
    start = text.find("with tab_pdf:")
    new_pdf_tab = r'''
with tab_pdf:
    desk_intro(
        "PDF Report",
        "Download the latest clean MEPZ Trade Intelligence PDF generated from complete, non-duplicate news.",
        "ðŸ“„",
    )

    latest_pdf = latest_pdf_file()

    if latest_pdf is None:
        st.error("PDF could not be generated. Please check NewsBotOutput folder and PDF logs.")
        st.code(str(PDF_OUTPUT_DIR))
    else:
        pdf_bytes = latest_pdf.read_bytes()

        st.success(f"Latest PDF ready: {latest_pdf.name}")
        st.caption("Only complete news with Summary, Trade Impact, SEZ Relevance and TAP Relevance are included. Duplicate/repetitive stories are removed.")

        st.download_button(
            label="Download Latest PDF Report",
            data=pdf_bytes,
            file_name=latest_pdf.name,
            mime="application/pdf",
            use_container_width=True,
        )

        with st.expander("PDF quality log"):
            log_file = Path(r"E:\Python project for bot\NewsExportImport\pdf_duplicate_removed_log.txt")
            if log_file.exists():
                st.text(log_file.read_text(encoding="utf-8", errors="ignore")[-5000:])
            else:
                st.info("PDF quality log not yet available.")
'''
    text = text[:start] + new_pdf_tab.strip() + "\n"

path.write_text(text, encoding="utf-8")
print("Dashboard final UI/PDF cleanup applied.")
print("Backup:", backup)
'@

Set-Content -Path "$AutoDir\patch_dashboard_final.py" -Value $DashboardPatch -Encoding UTF8
& $Python "$AutoDir\patch_dashboard_final.py"

# ------------------------------------------------------------
# 6. Patch newsbot summary prompt for future summaries
# ------------------------------------------------------------
$PromptPatch = @'
from pathlib import Path

path = Path(r"E:\Python project for bot\NewsExportImport\newsbot.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_final_summary_prompt.py")
backup.write_text(text, encoding="utf-8")

instruction = """
IMPORTANT SUMMARY STYLE:
Write the main news summary in 2 to 3 crisp official sentences, around 45 to 75 words.
Do not write only one short line.
Focus on what happened, why it matters, and the trade / SEZ / TAP relevance.
Use formal government-style language.
"""

start = text.find("def call_gemini_for_summary")
if start != -1:
    end = text.find("\ndef ", start + 1)
    if end == -1:
        end = len(text)

    block = text[start:end]

    if "IMPORTANT SUMMARY STYLE" not in block:
        for marker in ['prompt = f"""', "prompt = f'''", 'prompt = """', "prompt = '''"]:
            pos = block.find(marker)
            if pos != -1:
                insert_pos = pos + len(marker)
                block = block[:insert_pos] + "\n" + instruction + "\n" + block[insert_pos:]
                text = text[:start] + block + text[end:]
                break

path.write_text(text, encoding="utf-8")
print("Newsbot Gemini prompt patched for 2-3 sentence summaries.")
print("Backup:", backup)
'@

Set-Content -Path "$AutoDir\patch_newsbot_prompt.py" -Value $PromptPatch -Encoding UTF8
& $Python "$AutoDir\patch_newsbot_prompt.py"

# ------------------------------------------------------------
# 7. Compile files
# ------------------------------------------------------------
& $Python -m py_compile "$NewsBot\notify_news_ready.py"
& $Python -m py_compile "$NewsBot\generate_local_pdf_from_db.py"
& $Python -m py_compile "$NewsBot\newsbot.py"
& $Python -m py_compile "$Dashboard\dashboard.py"

# ------------------------------------------------------------
# 8. Create startup shortcut without admin
# ------------------------------------------------------------
$Startup = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup"
Copy-Item "$AutoDir\start_mepz_full_system_hidden.vbs" "$Startup\start_mepz_full_system_hidden.vbs" -Force

# Prevent sleep
powercfg /change standby-timeout-ac 0
powercfg /change monitor-timeout-ac 0

Write-Host ""
Write-Host "FINAL MEPZ REPAIR COMPLETED."
Write-Host "Use this command to start the full system:"
Write-Host "wscript C:\MEPZ_Auto\start_mepz_full_system_hidden.vbs"
Write-Host ""
Write-Host "PDF generator: $NewsBot\generate_local_pdf_from_db.py"
Write-Host "Timer script: C:\MEPZ_Auto\mepz_newsbot_timer.ps1"
Write-Host "Website starter: C:\MEPZ_Auto\start_mepz_full_system.ps1"


