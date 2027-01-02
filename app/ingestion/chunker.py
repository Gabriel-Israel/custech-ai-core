import json
from pathlib import Path

RAW_DIR = Path("data/raw")
OUT_FILE = Path("data/processed/chunks.json")
MANUAL_DIR = Path("data/manual")   # hand-collected facts, tracked in Git
MAX_CHARS = 500      # upper size of a normal chunk
MIN_CHARS = 60       # drop fragments shorter than this (buttons, stray labels)

# Paragraphs that carry no knowledge (buttons, carousel labels)
DROP_PARAGRAPHS = {
    "read more", "learn more", "register now", "check now", "pay now",
    "view calendar", "start registration", "previous", "latest",
    "check admission status", "read all news", "skip to main content",
}

# Header cells and heading lines of the UTME table page. Row data is rebuilt
# as labelled sentences, so these add only noise.
TABLE_HEADER_CELLS = {
    "#", "faculty / college", "programme", "core utme subjects",
    "utme options", "o'level core", "o'level options", "cut-off",
    "university releases minimum utme cut-off marks for 2026/2027 admissions",
    "custech \u2013 2024/2025 post utme entry requirements",
    "custech - 2024/2025 post utme entry requirements",
    "2026/2027 post utme entry requirements",
    "utme & o'level subject combinations | approved cut-off marks",
}

# Per-page rules, matched against the end of the URL.
# start_at: keep only the text from this marker onward
# status / note: stored on each chunk, and the note is written into the chunk text
PAGE_RULES = {
    "campusguidian-help": {"status": "campusguidian-help", "note": ""},
    "admission-requirements-2026-2027.pdf": {"status": "admissions-2026-2027", "note": ""},    
    "student-handbook-2025.pdf": {"status": "handbook-2025", "note": ""},   
    "fee-schedule-2025-2026.pdf": {"status": "fees-2025-2026", "note": ""},
    "computing-curriculum-2025-2026.pdf": {"status": "curriculum-2025-2026", "note": ""}, 
    "/2026-2027-academic-calendar": {
        "start_at": "CUSTECH Releases 2026/2027 Academic Calendar",
        "status": "original-partly-superseded",
        "note": (
            "ORIGINAL 2026/2027 academic calendar, approved by Senate on 2 September 2026. "
            "The resumption dates and registration deadlines in it were later changed by the "
            "adjusted calendar circular of 25 September 2026. If the two differ, the adjusted "
            "dates apply. The matriculation date given here may also have changed, because the "
            "university said a supplementary calendar would announce a new date."
        ),
    },
    "/adjusted-2026-2027-academic-calendar": {
        "status": "adjusted-current",
        "note": (
            "ADJUSTED 2026/2027 calendar circular dated 25 September 2026. These resumption "
            "dates and registration deadlines replace those in the original calendar."
        ),
    },
}



def normalise(p: str) -> str:
    return p.strip().lower().replace("\u2011", "-").replace("\u2019", "'")


def find_rule(url: str) -> dict | None:
    for suffix, rule in PAGE_RULES.items():
        if url.rstrip("/").endswith(suffix):
            return rule
    return None


def split_into_chunks(text_paragraphs: list[str], max_chars: int = MAX_CHARS) -> list[str]:
    """Group paragraphs together until a chunk reaches max_chars."""
    chunks: list[str] = []
    current = ""
    for para in text_paragraphs:
        if current and len(current) + len(para) + 2 > max_chars:
            chunks.append(current)
            current = para
        else:
            current = f"{current}\n\n{para}" if current else para
    if current:
        chunks.append(current)
    return chunks


def extract_cutoff_rows(paragraphs: list[str]) -> tuple[list[list[str]], list[str]]:
    """A table row is a paragraph of 8 lines: number, faculty, programme,
    core UTME, UTME options, O'Level core, O'Level options, cut-off."""
    rows, rest = [], []
    for p in paragraphs:
        lines = [ln.strip() for ln in p.split("\n") if ln.strip()]
        if len(lines) == 8 and lines[0].isdigit() and lines[7].isdigit():
            rows.append(lines[1:])
        else:
            rest.append(p)
    return rows, rest


def row_to_sentence(row: list[str]) -> str:
    faculty, programme, core, options, ol_core, ol_options, cutoff = row

    def clean(v: str) -> str:
        return "none" if v.strip() in ("\u2014", "-", "\u2013") else v.strip()

    # Programme name and cut-off come first so they dominate the embedding
    return (
        f"{programme}: minimum UTME cut-off mark is {cutoff}. "
        f"Admission requirements for {programme} at CUSTECH ({faculty}), 2026/2027. "
        f"Core UTME subjects: {clean(core)}. "
        f"UTME options: {clean(options)}. "
        f"O'Level core subjects: {clean(ol_core)}. "
        f"O'Level options: {clean(ol_options)}."
    )


def main() -> None:
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    all_chunks = []
    seen = set()

    for path in sorted(list(RAW_DIR.glob("*.json")) + list(MANUAL_DIR.glob("*.json"))):
        page = json.loads(path.read_text(encoding="utf-8"))
        text = page["text"]

        rule = find_rule(page["url"])
        status = rule["status"] if rule else "current"
        note = rule["note"] if rule else ""
        if rule and "start_at" in rule:
            idx = text.find(rule["start_at"])
            if idx == -1:
                print(f"WARNING: marker not found on {page['url']}, keeping the whole page")
            else:
                text = text[idx:]

        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        paragraphs = [p for p in paragraphs if normalise(p) not in DROP_PARAGRAPHS]

        row_chunks: list[str] = []
        if "cut-off" in page["url"]:
            rows, paragraphs = extract_cutoff_rows(paragraphs)
            paragraphs = [p for p in paragraphs if normalise(p) not in TABLE_HEADER_CELLS]
            row_chunks = [row_to_sentence(r) for r in rows]
            print(f"{page['url']}: converted {len(rows)} table rows")
            if not rows:
                print("WARNING: no table rows found, check the row format")

        text_chunks = split_into_chunks(paragraphs)
        for i, chunk in enumerate(text_chunks + row_chunks):
            is_row = i >= len(text_chunks)
            if not is_row and len(chunk) < MIN_CHARS:
                continue
            if note:
                chunk = f"[{note}]\n\n{chunk}"
            if chunk in seen:
                continue
            seen.add(chunk)
            all_chunks.append({
                "chunk_id": f"{path.stem}-{'row' if is_row else 'text'}{i}",
                "text": chunk,
                "url": page["url"],
                "title": page["title"],
                "fetched_at": page["fetched_at"],
                "status": status,
            })

    OUT_FILE.write_text(json.dumps(all_chunks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(all_chunks)} chunks to {OUT_FILE}")


if __name__ == "__main__":
    main()