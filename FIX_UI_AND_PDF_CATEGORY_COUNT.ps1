$NewsBot = "E:\Python project for bot\NewsExportImport"
$Dashboard = "E:\Python project for bot\MEPZDashboard"
$Python = "E:\Python\Python314\python.exe"
$AutoDir = "C:\MEPZ_Auto"

New-Item -ItemType Directory -Path $AutoDir -Force | Out-Null

# ------------------------------------------------------------
# 1. Patch PDF generator: Add Category Count table
# ------------------------------------------------------------
$PdfPatch = @'
from pathlib import Path
import re

path = Path(r"E:\Python project for bot\NewsExportImport\generate_local_pdf_from_db.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_category_count.py")
backup.write_text(text, encoding="utf-8")

# Add Table imports
text = text.replace(
    "from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether",
    "from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether, Table, TableStyle"
)

# Add smart category display helper
helper = r'''

def smart_category_name(value):
    value = clean(value)
    if not value:
        return ""

    value = value.replace("_", " ")
    value = value.replace("/", " / ")
    value = value.replace("-", " - ")
    value = re.sub(r"\s+", " ", value).strip()

    acronyms = {
        "FTA", "EU", "UK", "US", "MEPZ", "TAP", "SEZ", "DGFT", "CEPA", "CETA",
        "GST", "IGST", "EOU", "DTA", "FTWZ"
    }

    words = []
    for word in value.split(" "):
        clean_word = word.strip()
        if not clean_word:
            continue

        upper_word = clean_word.upper()

        if upper_word in acronyms:
            words.append(upper_word)
        elif clean_word in ["-", "/", "&"]:
            words.append(clean_word)
        else:
            words.append(clean_word[:1].upper() + clean_word[1:].lower())

    final = " ".join(words)
    final = final.replace(" - ", " - ")
    final = final.replace(" / ", " / ")
    return final


def raw_category_for_count(row, columns):
    raw = pick(row, columns, ["category", "news_category", "desk", "section"])
    if raw:
        return smart_category_name(raw)

    normalized = normalize_category(raw)
    return smart_category_name(normalized)
'''

if "def smart_category_name(" not in text:
    marker = "def duplicate_normalize"
    if marker not in text:
        raise SystemExit("Could not find duplicate_normalize marker in PDF file.")
    text = text.replace(marker, helper + "\n\n" + marker, 1)

# Add category count table before grouped sections
insert = r'''
    # Category Count table
    cat_counts = {}
    cat_order = []

    for row in rows:
        cat_name = raw_category_for_count(row, columns)
        if not cat_name:
            cat_name = "Uncategorised"

        if cat_name not in cat_counts:
            cat_counts[cat_name] = 0
            cat_order.append(cat_name)

        cat_counts[cat_name] += 1

    if cat_counts:
        story.append(Paragraph("Category Count", subhead_style))

        cat_count_data = [["Category", "Count"]]

        for cat_name in cat_order:
            cat_count_data.append([
                Paragraph(safe(cat_name), body_style),
                str(cat_counts[cat_name]),
            ])

        cat_table = Table(
            cat_count_data,
            colWidths=[4.55 * inch, 0.75 * inch],
            hAlign="LEFT",
            repeatRows=1,
        )

        cat_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("ALIGN", (1, 0), (1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.lightgrey),
            ("BACKGROUND", (0, 1), (-1, -1), colors.white),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))

        story.append(cat_table)
        story.append(Spacer(1, 12))
'''

if "cat_count_data" not in text:
    needle = "    grouped = {}\n"
    if needle not in text:
        raise SystemExit("Could not find grouped section in create_pdf.")
    text = text.replace(needle, insert + "\n" + needle, 1)

path.write_text(text, encoding="utf-8")

print("PDF Category Count table added.")
print("Backup saved:", backup)
'@

Set-Content -Path "$AutoDir\patch_pdf_category_count.py" -Value $PdfPatch -Encoding UTF8
& $Python "$AutoDir\patch_pdf_category_count.py"

# ------------------------------------------------------------
# 2. Patch Dashboard: remove floating icons + one-click PDF download
# ------------------------------------------------------------
$DashboardPatch = @'
from pathlib import Path
import re

path = Path(r"E:\Python project for bot\MEPZDashboard\dashboard.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_remove_float_oneclick_pdf.py")
backup.write_text(text, encoding="utf-8")

# Remove old floating search render calls
text = text.replace("render_floating_tools()", "# render_floating_tools() removed")
text = text.replace("render_floating_search()", "# render_floating_search() removed")
text = text.replace("floating_search()", "# floating_search() removed")

# Add aggressive CSS to hide floating search icon and right-side white icon/panel
css = r'''
# ---------- MEPZ remove floating icons ----------
st.markdown("""
<style>
/* Remove custom floating search button/icon */
.mepz-floating-search,
.mepz-search-fab,
.floating-search,
.floating-tools,
.search-float,
.search-fab,
#floating-search,
#floating-tools,
#search-fab {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
}

/* Remove fixed right-side white icon/panel created by old UI */
div[style*="position: fixed"][style*="right"] {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
}

/* Remove floating button-like white blocks */
button[title*="Search"],
button[aria-label*="Search"],
div[aria-label*="Search"] {
    display: none !important;
}

/* Keep dropdown text readable */
div[data-baseweb="select"] > div,
div[data-baseweb="select"] span,
div[data-baseweb="select"] input,
div[role="option"],
div[role="option"] span {
    color: #12355B !important;
    -webkit-text-fill-color: #12355B !important;
    font-weight: 700 !important;
}
</style>
""", unsafe_allow_html=True)
# ---------- End MEPZ remove floating icons ----------
'''

if "MEPZ remove floating icons" not in text:
    marker = "import streamlit as st"
    if marker not in text:
        raise SystemExit("Could not find import streamlit as st")
    text = text.replace(marker, marker + "\n\n" + css, 1)

# Ensure PDF paths point to final generator
if "PDF_OUTPUT_DIR" in text:
    text = re.sub(
        r'PDF_OUTPUT_DIR\s*=\s*Path\([\s\S]*?\)',
        'PDF_OUTPUT_DIR = Path(r"D:\\Python project for bot\\NewsExportImport\\NewsBotOutput")',
        text,
        count=1,
    )
else:
    text = text.replace(
        "import streamlit as st",
        "import streamlit as st\nfrom pathlib import Path\nPDF_OUTPUT_DIR = Path(r\"D:\\Python project for bot\\NewsExportImport\\NewsBotOutput\")",
        1,
    )

if "PDF_GENERATOR_FILE" in text:
    text = re.sub(
        r'PDF_GENERATOR_FILE\s*=\s*Path\([\s\S]*?\)',
        'PDF_GENERATOR_FILE = Path(r"D:\\Python project for bot\\NewsExportImport\\generate_local_pdf_from_db.py")',
        text,
        count=1,
    )
else:
    text = text.replace(
        "PDF_OUTPUT_DIR = Path(r\"D:\\Python project for bot\\NewsExportImport\\NewsBotOutput\")",
        "PDF_OUTPUT_DIR = Path(r\"D:\\Python project for bot\\NewsExportImport\\NewsBotOutput\")\nPDF_GENERATOR_FILE = Path(r\"D:\\Python project for bot\\NewsExportImport\\generate_local_pdf_from_db.py\")",
        1,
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
    import os

    PDF_OUTPUT_DIR = Path(r"E:\Python project for bot\NewsExportImport\NewsBotOutput")
    PDF_GENERATOR_FILE = Path(r"E:\Python project for bot\NewsExportImport\generate_local_pdf_from_db.py")
    PDF_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    today = datetime.now().strftime("%Y-%m-%d")
    today_pdf = PDF_OUTPUT_DIR / f"Trade_News_{today}.pdf"

    # Auto-generate today's PDF silently when PDF tab opens.
    if not today_pdf.exists() and PDF_GENERATOR_FILE.exists():
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"

        subprocess.run(
            [r"E:\Python\Python314\python.exe", str(PDF_GENERATOR_FILE), "--slot", "evening"],
            cwd=r"E:\Python project for bot\NewsExportImport",
            capture_output=True,
            text=True,
            env=env,
        )

    if today_pdf.exists():
        return today_pdf

    files = list(PDF_OUTPUT_DIR.glob("*.pdf"))
    if not files:
        return None

    return max(files, key=lambda p: p.stat().st_mtime)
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

# Replace PDF tab with one-click download only
if "with tab_pdf:" in text:
    start = text.find("with tab_pdf:")

    new_pdf_tab = r'''
with tab_pdf:
    desk_intro(
        "PDF Report",
        "Download the latest clean MEPZ Trade Intelligence PDF. The report is prepared automatically when this tab opens.",
        "ðŸ“„",
    )

    latest_pdf = latest_pdf_file()

    if latest_pdf is None:
        st.error("PDF is not available. Please check whether the newsbot has created data in SQLite.")
        st.code(r"E:\Python project for bot\NewsExportImport\NewsBotOutput")
    else:
        pdf_bytes = latest_pdf.read_bytes()

        st.success(f"Latest PDF ready: {latest_pdf.name}")
        st.caption("PDF includes Category Count, complete news only, and duplicate/repetitive stories are removed.")

        st.download_button(
            label="Download Latest PDF Report",
            data=pdf_bytes,
            file_name=latest_pdf.name,
            mime="application/pdf",
            use_container_width=True,
        )

        with st.expander("View PDF quality log"):
            log_file = Path(r"E:\Python project for bot\NewsExportImport\pdf_duplicate_removed_log.txt")
            if log_file.exists():
                st.text(log_file.read_text(encoding="utf-8", errors="ignore")[-5000:])
            else:
                st.info("PDF quality log is not available yet.")
'''
    text = text[:start] + new_pdf_tab.strip() + "\n"

path.write_text(text, encoding="utf-8")

print("Dashboard floating icons removed and one-click PDF tab applied.")
print("Backup saved:", backup)
'@

Set-Content -Path "$AutoDir\patch_dashboard_icons_oneclick_pdf.py" -Value $DashboardPatch -Encoding UTF8
& $Python "$AutoDir\patch_dashboard_icons_oneclick_pdf.py"

# ------------------------------------------------------------
# 3. Compile
# ------------------------------------------------------------
& $Python -m py_compile "$NewsBot\generate_local_pdf_from_db.py"
& $Python -m py_compile "$Dashboard\dashboard.py"

Write-Host ""
Write-Host "FIX COMPLETED."
Write-Host "Now restart the website."


