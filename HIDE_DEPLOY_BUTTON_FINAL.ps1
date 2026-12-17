$DashboardDir = "E:\Python project for bot\MEPZDashboard"
$DashboardFile = "$DashboardDir\dashboard.py"
$Python = "E:\Python\Python314\python.exe"
$AutoDir = "C:\MEPZ_Auto"

New-Item -ItemType Directory -Path "$DashboardDir\.streamlit" -Force | Out-Null
New-Item -ItemType Directory -Path "$env:USERPROFILE\.streamlit" -Force | Out-Null
New-Item -ItemType Directory -Path $AutoDir -Force | Out-Null

@'
[client]
toolbarMode = "minimal"
showErrorDetails = "none"

[browser]
gatherUsageStats = false

[server]
headless = true
'@ | Set-Content -Path "$DashboardDir\.streamlit\config.toml" -Encoding UTF8

@'
[client]
toolbarMode = "minimal"
showErrorDetails = "none"

[browser]
gatherUsageStats = false

[server]
headless = true
'@ | Set-Content -Path "$env:USERPROFILE\.streamlit\config.toml" -Encoding UTF8

$PatchPy = "$AutoDir\hide_streamlit_deploy_button_patch.py"

@'
from pathlib import Path
import re

path = Path(r"E:\Python project for bot\MEPZDashboard\dashboard.py")
text = path.read_text(encoding="utf-8", errors="ignore")

backup = path.with_suffix(".before_hide_deploy_button_final.py")
backup.write_text(text, encoding="utf-8")

# Remove old duplicate hide blocks
text = re.sub(
    r'\n?# ---------- FORCE HIDE STREAMLIT DEPLOY BUTTON ----------.*?# ---------- END FORCE HIDE STREAMLIT DEPLOY BUTTON ----------\n?',
    '\n',
    text,
    flags=re.DOTALL,
)

css_block = r'''
# ---------- FORCE HIDE STREAMLIT DEPLOY BUTTON ----------
st.markdown("""
<style>
/* Hide complete Streamlit top header / toolbar / deploy button */
header[data-testid="stHeader"],
[data-testid="stHeader"],
[data-testid="stToolbar"],
[data-testid="stToolbarActions"],
[data-testid="stStatusWidget"],
[data-testid="stDecoration"],
[data-testid="stAppDeployButton"],
.stAppDeployButton,
.stDeployButton,
#MainMenu,
footer {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    height: 0 !important;
    min-height: 0 !important;
    max-height: 0 !important;
    pointer-events: none !important;
}

/* Hide any button/link named Deploy */
button[title="Deploy"],
button[aria-label="Deploy"],
a[title="Deploy"],
a[aria-label="Deploy"],
div[title="Deploy"],
div[aria-label="Deploy"],
span:has(> button[title="Deploy"]) {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
}

/* Hide Streamlit fixed top-right toolbar containers */
div[class*="stToolbar"],
div[class*="DeployButton"],
div[class*="viewerBadge"],
div[class*="decoration"],
div[class*="statusWidget"] {
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
}

/* Remove empty top space */
.block-container {
    padding-top: 1rem !important;
}

.stApp {
    margin-top: 0 !important;
    padding-top: 0 !important;
}
</style>
""", unsafe_allow_html=True)
# ---------- END FORCE HIDE STREAMLIT DEPLOY BUTTON ----------
'''

def insert_after_set_page_config(source, block):
    marker = "st.set_page_config("
    start = source.find(marker)

    if start == -1:
        import_marker = "import streamlit as st"
        if import_marker in source:
            return source.replace(import_marker, import_marker + "\n\n" + block, 1)
        return block + "\n\n" + source

    depth = 0
    end = None

    for i in range(start, len(source)):
        ch = source[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                end = i + 1
                break

    if end is None:
        return source + "\n\n" + block

    return source[:end] + "\n\n" + block + "\n" + source[end:]

text = insert_after_set_page_config(text, css_block)

path.write_text(text, encoding="utf-8")

print("Deploy button hard-hide patch applied.")
print("Backup saved here:")
print(backup)
'@ | Set-Content -Path $PatchPy -Encoding UTF8

& $Python $PatchPy
& $Python -m py_compile $DashboardFile

@'
@echo off
set STREAMLIT_CLIENT_TOOLBAR_MODE=minimal
set STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
set STREAMLIT_SERVER_HEADLESS=true

cd /d "E:\Python project for bot\MEPZDashboard"

E:\Python\Python314\python.exe -m streamlit run dashboard.py --server.address 0.0.0.0 --server.port 8501 --client.toolbarMode minimal --browser.gatherUsageStats false --server.headless true
'@ | Set-Content -Path "$AutoDir\start_website_no_deploy.cmd" -Encoding ASCII

Write-Host "Deploy button final hide patch completed."
Write-Host "Use this starter from now:"
Write-Host "C:\MEPZ_Auto\start_website_no_deploy.cmd"


