from pathlib import Path

path = Path(r"E:\Python project for bot\NewsExportImport\official_central_sez_site_collector.py")
text = path.read_text(encoding="utf-8", errors="ignore")

# Reduce timeout so one bad website will not block the whole collector.
text = text.replace("REQUEST_TIMEOUT = 45", "REQUEST_TIMEOUT = 8")
text = text.replace("REQUEST_TIMEOUT = 20", "REQUEST_TIMEOUT = 8")

# Add skip list after REQUEST_TIMEOUT
if "SKIP_OFFICIAL_SITES" not in text:
    text = text.replace(
        "REQUEST_TIMEOUT = 8",
        '''REQUEST_TIMEOUT = 8

# Some official websites timeout or block Python requests.
# Keep them skipped here so the collector does not get stuck.
SKIP_OFFICIAL_SITES = {
    "VSEZ - Visakhapatnam",
}'''
    )

# Add skip logic inside main loop
old = '''    for category_name, site_info in CENTRAL_SEZ_SITES.items():
        print("")
        print("SEZ:", category_name)

        all_links = []'''

new = '''    for category_name, site_info in CENTRAL_SEZ_SITES.items():
        print("")
        print("SEZ:", category_name)

        if category_name in SKIP_OFFICIAL_SITES:
            print("Skipped official website collection because this site is timing out.")
            print("VSEZ news can still come from Google News / central_sez_month_collector.py.")
            continue

        all_links = []'''

if old in text:
    text = text.replace(old, new, 1)

path.write_text(text, encoding="utf-8")

print("Official Central SEZ collector patched.")
print("VSEZ official website will be skipped.")
print("Timeout reduced to 8 seconds.")



