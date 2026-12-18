import requests
from bs4 import BeautifulSoup, Comment

from fetch_pages import HEADERS, MAX_NOISE_CHARS, NOISE_HINTS, URLS

WORD = "guarantee"

html = requests.get(URLS[2], headers=HEADERS, timeout=30).text
soup = BeautifulSoup(html, "lxml")

for node in soup.find_all(string=lambda s: s and WORD in s.lower()):
    if isinstance(node, Comment):
        continue   # skip invisible comments, we want the visible text
    print("VISIBLE TEXT:", " ".join(node.split())[:110], "\n")
    el = node.parent
    while el is not None and el.name != "[document]":
        attrs = el.attrs or {}
        label = (" ".join(attrs.get("class", [])) + " " + (attrs.get("id") or "")).strip()
        size = len(el.get_text(strip=True))
        hits = [h for h in NOISE_HINTS if h in label.lower()]
        flag = ""
        if hits and size <= MAX_NOISE_CHARS and el.name not in ("html", "body"):
            flag = f"   <-- REMOVED by hint {hits}"
        print(f"<{el.name}> class/id='{label[:70]}' size={size}{flag}")
        el = el.parent
    print()