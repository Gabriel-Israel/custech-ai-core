import sys
from pathlib import Path

from pypdf import PdfReader

sys.stdout.reconfigure(encoding="utf-8")

path = Path(sys.argv[1])
reader = PdfReader(str(path))
pages = [(p.extract_text() or "") for p in reader.pages]

total = sum(len(t) for t in pages)
empty = [i for i, t in enumerate(pages, 1) if len(t.strip()) < 50]

print(f"File: {path.name}")
print(f"Pages: {len(pages)}")
print(f"Total characters extracted: {total}")
print(f"Average per page: {total // max(len(pages), 1)}")
print(f"Pages with almost no text (likely scanned images): {len(empty)}")
if empty:
    print(f"  first few: {empty[:15]}")

mid = len(pages) // 2
print(f"\n--- Sample: page {mid + 1} (first 700 characters) ---")
print(pages[mid][:700])