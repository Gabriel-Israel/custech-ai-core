import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

URLS_FILE = Path("data/urls.txt")


def load_urls() -> list[str]:
    lines = URLS_FILE.read_text(encoding="utf-8-sig").splitlines()
    return [ln.strip() for ln in lines if ln.strip() and not ln.strip().startswith("#")]


URLS = load_urls()

OUT_DIR = Path("data/raw")
HEADERS = {"User-Agent": "CUSTECH-AI-Core-Student-Project/0.1 (academic research)"}
NOISE_TAGS = ["script", "style", "nav", "header", "footer", "form", "noscript", "iframe", "svg"]

# Elements whose class or id contains one of these words are treated as page furniture,
# but only if they are small (see MAX_NOISE_CHARS)
NOISE_HINTS = ["menu", "header", "footer", "sidebar", "breadcrumb", "navigation", "navbar"]
MAX_NOISE_CHARS = 2000   # a bigger element is probably a page wrapper, so keep it

# Never remove an element whose class/id also contains one of these words
KEEP_HINTS = ["note", "notice", "content", "article", "entry"]

# Lines containing any of these are dropped so credentials never enter the knowledge base
BLOCKED_PHRASES = ["default password", "password:"]

MIN_PAGE_CHARS = 200   # if cleaning leaves less than this, something went wrong
MAX_ATTEMPTS = 3

# On this site the menu ends with this line. If the filters missed the menu, cut it off.
MENU_END_MARKER = "Check Latest News"
MENU_MAX_POSITION = 3000   # the marker only counts if it appears this early in the text

def strip_noise(soup: BeautifulSoup, use_hints: bool = True) -> None:
    for tag in soup(NOISE_TAGS):
        tag.decompose()
    if not use_hints:
        return
    for tag in soup.find_all(True):
        attrs = getattr(tag, "attrs", None)   # None if a parent was already removed
        if not attrs or tag.name in ("html", "body"):
            continue
        label = " ".join(attrs.get("class", [])) + " " + (attrs.get("id") or "")
        low = label.lower()
        if not any(hint in low for hint in NOISE_HINTS):
            continue
        if any(keep in low for keep in KEEP_HINTS):
            continue   # e.g. 'footer-note' holds real content
        if len(tag.get_text(strip=True)) > MAX_NOISE_CHARS:
            continue   # too big to be a menu, likely wraps the real content
        tag.decompose()


def extract_text(html: str, use_hints: bool) -> tuple[str, str]:
    soup = BeautifulSoup(html, "lxml")
    title = soup.title.get_text(strip=True) if soup.title else ""
    strip_noise(soup, use_hints)
    root = soup.body or soup
    text = root.get_text(separator="\n")
    text = re.sub(r"\n\s*\n+", "\n\n", text)   # collapse blank lines
    lines = [
        ln for ln in text.splitlines()
        if not any(p in ln.lower() for p in BLOCKED_PHRASES)
    ]
    text = "\n".join(lines)
    text = re.sub(r"[ \t]+", " ", text).strip()
    idx = text.find(MENU_END_MARKER)
    if 0 <= idx < MENU_MAX_POSITION:   # the filters missed the site menu, so cut it off
        text = text[idx + len(MENU_END_MARKER):].strip()
    return title, text


def clean_text(html: str) -> tuple[str, str, bool]:
    """Returns (title, text, used_fallback)."""
    title, text = extract_text(html, use_hints=True)
    if len(text) >= MIN_PAGE_CHARS:
        return title, text, False
    title, text = extract_text(html, use_hints=False)
    return title, text, True


def fetch(url: str) -> str | None:
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            return resp.text
        except requests.RequestException as e:
            print(f"RETRY   {url}  attempt {attempt}/{MAX_ATTEMPTS} ({type(e).__name__})")
            time.sleep(3 * attempt)
    return None


def slugify(url: str) -> str:
    slug = re.sub(r"https?://", "", url).strip("/")
    return re.sub(r"[^a-zA-Z0-9]+", "-", slug).strip("-")[:100] or "home"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for url in URLS:
        html = fetch(url)
        if html is None:
            print(f"FAILED  {url}")
            continue
        title, text, used_fallback = clean_text(html)
        if used_fallback:
            print(f"FALLBACK {url}  (class filter removed too much; used tag filter only)")
        if len(text) < MIN_PAGE_CHARS:
            print(f"WARNING {url}  only {len(text)} chars after cleaning")
        record = {
            "url": url,
            "title": title,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "text": text,
        }
        path = OUT_DIR / f"{slugify(url)}.json"
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"OK      {url}  ({len(text)} chars) -> {path}")
        time.sleep(1.5)   # be polite to the university server


if __name__ == "__main__":
    main()