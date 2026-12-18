import re

import requests
from bs4 import BeautifulSoup

from fetch_pages import HEADERS, MAX_NOISE_CHARS, NOISE_HINTS, NOISE_TAGS

URL = "https://custech.edu.ng/university-releases-minimum-utme-cut-off-marks-for-2026-2027-admissions/"
WORD = "guarantee"


def main() -> None:
    html = requests.get(URL, headers=HEADERS, timeout=30).text
    print(f"1. Word '{WORD}' in the raw HTML the server sends: {WORD in html.lower()}")

    soup = BeautifulSoup(html, "lxml")
    node = soup.find(string=re.compile(WORD, re.I))
    if node is None:
        print("2. Not found in parsed text. It may be loaded later by JavaScript,")
        print("   or sit inside a script block, which requests cannot see.")
        return

    print("2. Where it sits, from the text upward (the first marked line is the culprit):\n")
    el = node.parent
    while el is not None and el.name != "[document]":
        attrs = el.attrs or {}
        label = (" ".join(attrs.get("class", [])) + " " + (attrs.get("id") or "")).strip()
        size = len(el.get_text(strip=True))
        reasons = []
        if el.name in NOISE_TAGS:
            reasons.append("tag filter")
        hits = [h for h in NOISE_HINTS if h in label.lower()]
        if hits and size <= MAX_NOISE_CHARS and el.name not in ("html", "body"):
            reasons.append(f"class/id filter {hits}")
        flag = f"   <-- REMOVED by {', '.join(reasons)}" if reasons else ""
        print(f"<{el.name}> class/id='{label[:70]}' text size={size}{flag}")
        el = el.parent


if __name__ == "__main__":
    main()