from pathlib import Path

path = Path(r"E:\Python project for bot\NewsExportImport\official_central_sez_site_collector.py")
text = path.read_text(encoding="utf-8")

# Longer timeout
text = text.replace("REQUEST_TIMEOUT = 20", "REQUEST_TIMEOUT = 45")

# Add more CSEZ fallback URLs
if '"http://www.csez.com/",' not in text:
    text = text.replace(
'''        "pages": [
            "https://csez.com/",
        ],''',
'''        "pages": [
            "https://csez.com/",
            "https://www.csez.com/",
            "http://csez.com/",
            "http://www.csez.com/",
        ],'''
    )

# Add more VSEZ fallback URLs
if '"http://vsez.gov.in/",' not in text:
    text = text.replace(
'''        "pages": [
            "https://vsez.gov.in/",
            "https://vsez.gov.in/whats-new/",
        ],''',
'''        "pages": [
            "https://vsez.gov.in/",
            "https://vsez.gov.in/whats-new/",
            "http://vsez.gov.in/",
            "http://vsez.gov.in/whats-new/",
            "https://www.vsez.gov.in/",
            "https://www.vsez.gov.in/whats-new/",
        ],'''
    )

# Replace fetch_page with stronger retry version
start = text.find("def fetch_page(url):")
end = text.find("def extract_links_from_page", start)

if start == -1 or end == -1:
    raise SystemExit("Could not find fetch_page block.")

new_fetch = r'''def build_url_variants(url):
    variants = []

    def add(value):
        if value and value not in variants:
            variants.append(value)

    add(url)

    if url.startswith("https://"):
        add("http://" + url[len("https://"):])

    if url.startswith("http://"):
        add("https://" + url[len("http://"):])

    if "://" in url:
        scheme, rest = url.split("://", 1)

        if not rest.startswith("www."):
            add(scheme + "://www." + rest)

            if scheme == "https":
                add("http://www." + rest)
            else:
                add("https://www." + rest)

    return variants


def fetch_page(url):
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-IN,en;q=0.9",
        "Connection": "close",
    }

    try:
        requests.packages.urllib3.disable_warnings()
    except Exception:
        pass

    last_error = None

    for candidate_url in build_url_variants(url):
        for verify_ssl in [True, False]:
            try:
                response = requests.get(
                    candidate_url,
                    headers=headers,
                    timeout=REQUEST_TIMEOUT,
                    verify=verify_ssl,
                    allow_redirects=True,
                )

                if response.status_code < 400 and len(response.text.strip()) > 100:
                    return response.text

                last_error = f"{candidate_url} returned HTTP {response.status_code}"

            except Exception as error:
                last_error = f"{candidate_url} failed: {error}"

    raise RuntimeError(last_error or "All URL variants failed")


'''

text = text[:start] + new_fetch + "\n\n" + text[end:]

path.write_text(text, encoding="utf-8")

print("official_central_sez_site_collector.py patched.")
print("Added CSEZ/VSEZ fallback URLs and stronger retry.")



