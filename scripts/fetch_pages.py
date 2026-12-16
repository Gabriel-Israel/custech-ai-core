import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

URLS = [
    "https://custech.edu.ng/",
    "https://custech.edu.ng/the-birth-of-a-vision/",
    "https://custech.edu.ng/university-releases-minimum-utme-cut-off-marks-for-2026-2027-admissions/",
    "https://custech.edu.ng/2026-2027-academic-calendar/",
    "https://custech.edu.ng/adjusted-2026-2027-academic-calendar/",
    "https://custech.edu.ng/vice-chancellor/",
    "https://custech.edu.ng/registrar/",
    "https://custech.edu.ng/bursar/",
    "https://eportal.custech.edu.ng/",
]

OUT_DIR = Path("data/raw")
HEADERS = {"User-Agent": "CUSTECH-AI-Core-Student-Project/0.1 (academic research)"}
NOISE_TAGS = ["script", "style", "nav", "header", "footer", "form", "noscript", "iframe", "svg"]

# Lines containing any of these are dropped so credentials never enter the knowledge base
BLOCKED_PHRASES = ["default password", "password:"]


def clean_text(html: str) -> tuple[str, str]:
    soup = BeautifulSoup(html, "lxml")
    title = soup.title.get_text(strip=True) if soup.title else ""
    for tag in soup(NOISE_TAGS):
        tag.decompose()
    root = soup.find("main") or soup.find("article") or soup.body or soup
    text = root.get_text(separator="\n")
    text = re.sub(r"\n\s*\n+", "\n\n", text)   # collapse blank lines
    lines = [
        ln for ln in text.splitlines()
        if not any(p in ln.lower() for p in BLOCKED_PHRASES)
    ]
    text = "\n".join(lines)
    text = re.sub(r"[ \t]+", " ", text).strip()
    return title, text


def slugify(url: str) -> str:
    slug = re.sub(r"https?://", "", url).strip("/")
    return re.sub(r"[^a-zA-Z0-9]+", "-", slug).strip("-")[:100] or "home"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for url in URLS:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
        except requests.RequestException as e:
            print(f"FAILED  {url}  ({e})")
            continue
        title, text = clean_text(resp.text)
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