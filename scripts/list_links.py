import sys
from urllib.parse import urldefrag, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from fetch_pages import HEADERS

START = sys.argv[1] if len(sys.argv) > 1 else "https://custech.edu.ng/"
SKIP_PARTS = ("wp-json", "xmlrpc", "wp-login", "/feed", "?replytocom", "wp-admin")
SKIP_EXT = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".css", ".js", ".ico")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    html = requests.get(START, headers=HEADERS, timeout=30).text
    soup = BeautifulSoup(html, "lxml")

    found: dict[str, str] = {}
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        url, _ = urldefrag(urljoin(START, href))
        if not urlparse(url).netloc.endswith("custech.edu.ng"):
            continue
        low = url.lower()
        if any(p in low for p in SKIP_PARTS) or low.endswith(SKIP_EXT):
            continue
        text = " ".join(a.get_text().split())[:60] or "(no text)"
        found.setdefault(url, text)

    lines = []
    for url, text in sorted(found.items()):
        tag = "[PDF] " if url.lower().endswith(".pdf") else ""
        lines.append(f"{tag}{text} | {url}")

    out = "\n".join(lines)
    print(out)
    print(f"\n{len(found)} links found on {START}")
    with open("data/links_found.txt", "w", encoding="utf-8") as f:
        f.write(out)


if __name__ == "__main__":
    main()