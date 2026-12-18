import re

import requests
from bs4 import BeautifulSoup

from fetch_pages import BLOCKED_PHRASES, HEADERS, URLS, strip_noise

URL = URLS[2]   # the UTME cut-off page
WORD = "guarantee"


def has(text: str) -> bool:
    return WORD in text.lower()


def main() -> None:
    html = requests.get(URL, headers=HEADERS, timeout=30).text
    print(f"A. word in raw HTML:                         {has(html)}")

    soup = BeautifulSoup(html, "lxml")
    node = soup.find(string=re.compile(WORD, re.I))
    if node is None:
        print("B. word not found in parsed HTML")
        return
    print(f"B. what kind of node holds it:               {type(node).__name__}")
    print(f"   its text starts: {str(node).strip()[:120]!r}")

    body_text = (soup.body or soup).get_text(separator="\n")
    print(f"C. in body.get_text() with no filtering:     {has(body_text)}")

    soup_tags = BeautifulSoup(html, "lxml")
    strip_noise(soup_tags, use_hints=False)
    print(f"D. after tag filter only:                    {has((soup_tags.body or soup_tags).get_text(separator=chr(10)))}")

    soup_full = BeautifulSoup(html, "lxml")
    strip_noise(soup_full, use_hints=True)
    full_text = (soup_full.body or soup_full).get_text(separator="\n")
    print(f"E. after tag + class filters:                {has(full_text)}")

    blocked = [ln for ln in full_text.splitlines()
               if has(ln) and any(p in ln.lower() for p in BLOCKED_PHRASES)]
    print(f"F. lines with the word that the line filter would drop: {len(blocked)}")


if __name__ == "__main__":
    main()