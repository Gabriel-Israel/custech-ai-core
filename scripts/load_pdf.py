import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from pypdf import PdfReader

sys.stdout.reconfigure(encoding="utf-8")

PDF_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/pdfs/student-handbook.pdf")
OUT_DIR = Path("data/raw")

DOC_ID = "student-handbook-2025"
DOC_NAME = "CUSTECH Student Handbook 2025"
SOURCE_URL = "student-handbook-2025.pdf"

# PDF page numbers (not the printed ones)
SKIP_PAGES = {1, 3, 4, 5, 6, 7, 8}            # cover, table of contents, anthems
FOREWORD_PAGES = {2}
LEADERSHIP_PAGES = {9, 10, 11, 12, 13, 14}    # portrait pages: name, qualifications, office
LEADERSHIP_TITLE = "University leadership listed in the handbook"
LEADERSHIP_NOTE = (
    "[Officeholders as printed in the Student Handbook, Second Edition 2025. They may be out of "
    "date: the university website pages for the Registrar, Bursar and University Librarian list "
    "different people.]"
)

HEADER = "Confluence University of Science and Technology, Osara"
FOOTER_RE = re.compile(r"^Student Handbook\s+(\S+)\s+Second Edition 2025$")
CHAPTER_RE = re.compile(r"^CHAPTER (\d+)$")
HEADING_RE = re.compile(r"^(\d+\.\d+(?:\.\d+)*)\s+([A-Za-z].*)$")
ITEM_RE = re.compile(r"^(•|\d{1,2}\.\s|[a-z]\.\s|[ivx]{1,4}\.\s|\d{1,2}\s+[A-Z]|\d{1,2}$)")
MAX_PARA = 600


def clean_page(text: str) -> tuple[str | None, list[str]]:
    """Drop the repeated header and footer; return the printed page label and the body lines."""
    label = None
    kept = []
    for ln in (l.strip() for l in text.splitlines()):
        if not ln or ln == HEADER:
            continue
        m = FOOTER_RE.match(ln)
        if m:
            label = m.group(1)
            continue
        kept.append(ln)
    return label, kept


def join_lines(lines: list[str]) -> str:
    text = ""
    for ln in lines:
        text = text + ln if text.endswith("-") else f"{text} {ln}".strip()
    return text


def split_long(p: str, limit: int = MAX_PARA) -> list[str]:
    if len(p) <= limit:
        return [p]
    parts, cur = [], ""
    for sent in re.split(r"(?<=[.;:])\s+", p):
        if cur and len(cur) + len(sent) + 1 > limit:
            parts.append(cur)
            cur = sent
        else:
            cur = f"{cur} {sent}".strip()
    if cur:
        parts.append(cur)
    return parts


LIST_ITEM_RE = re.compile(r"^(•|\d{1,2}\.\s|[a-z]\.\s|[ivx]{1,4}\.\s)")
LIST_LIMIT = 650   # characters per list chunk, including the repeated lead-in sentence


def pack_list(lead: str, items: list[str]) -> list[str]:
    """Keep a list with its introducing sentence; repeat that sentence in every piece."""
    pieces: list[list[str]] = []
    cur: list[str] = []
    size = len(lead)
    for item in items:
        if cur and size + len(item) + 1 > LIST_LIMIT:
            pieces.append(cur)
            cur, size = [], len(lead)
        cur.append(item)
        size += len(item) + 1
    if cur:
        pieces.append(cur)
    return [lead + "\n" + "\n".join(piece) for piece in pieces]


def attach_lists(paras: list[str]) -> list[str]:
    out: list[str] = []
    i = 0
    while i < len(paras):
        is_lead = (
            i + 1 < len(paras)
            and not LIST_ITEM_RE.match(paras[i])
            and LIST_ITEM_RE.match(paras[i + 1])
        )
        if not is_lead:
            out.append(paras[i])
            i += 1
            continue
        j = i + 1
        items = []
        while j < len(paras) and LIST_ITEM_RE.match(paras[j]):
            items.append(paras[j])
            j += 1
        lead = paras[i]
        if len(lead) > 300:
            out.append(lead)   # keep the full paragraph once
            lead = re.split(r"(?<=[.;:])\s+", lead)[-1]   # repeat only its last sentence
        out.extend(pack_list(lead, items))
        i = j
    return out


def to_paragraphs(lines: list[str]) -> list[str]:
    """The PDF has hard line breaks and no blank lines, so rebuild paragraphs."""
    paras: list[str] = []
    cur: list[str] = []

    def flush() -> None:
        if cur:
            paras.append(join_lines(cur))
            cur.clear()

    for ln in lines:
        if not ln:
            flush()
            continue
        prev = cur[-1] if cur else ""
        short_end = bool(prev) and prev[-1] in ".:;" and len(prev) < 85
        if cur and (ITEM_RE.match(ln) or short_end):
            flush()
        cur.append(ln)
    flush()

    split = [piece for p in paras for piece in split_long(p)]
    return attach_lists(split)

def main() -> None:
    reader = PdfReader(str(PDF_PATH))
    sections: list[dict] = []
    state = {"current": None, "pending_title": False}

    def start(number: str, title: str, label: str) -> dict:
        sec = {"number": number, "title": title, "lines": [], "first": label, "last": label}
        sections.append(sec)
        state["current"] = sec
        return sec

    for page_no, page in enumerate(reader.pages, start=1):
        if page_no in SKIP_PAGES:
            continue
        label, lines = clean_page(page.extract_text() or "")
        label = label or str(page_no)

        if page_no in FOREWORD_PAGES:
            sec = start("", "Foreword", label)
            sec["lines"].extend(lines)
            continue

        if page_no in LEADERSHIP_PAGES:
            cur = state["current"]
            if cur is None or cur["title"] != LEADERSHIP_TITLE:
                cur = start("", LEADERSHIP_TITLE, label)
            cur["lines"].extend(lines + [""])   # blank line keeps each person separate
            cur["last"] = label
            continue

        for ln in lines:
            cur = state["current"]
            m = CHAPTER_RE.match(ln)
            if m:
                start(f"Chapter {m.group(1)}", "", label)
                state["pending_title"] = True
                continue
            h = HEADING_RE.match(ln)
            if h:
                start(h.group(1), h.group(2).strip(), label)
                state["pending_title"] = False
                continue
            if state["pending_title"] and ln.isupper():
                cur["title"] = f"{cur['title']} {ln}".strip()
                continue
            state["pending_title"] = False
            if cur is not None:
                cur["lines"].append(ln)

        if state["current"] is not None:
            state["current"]["last"] = label

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob(f"{DOC_ID}-*.json"):
        old.unlink()

    now = datetime.now(timezone.utc).isoformat()
    written: list[tuple[int, str]] = []
    for i, sec in enumerate(sections):
        text = "\n\n".join(to_paragraphs(sec["lines"]))
        if len(text) < 40:
            continue
        if sec["title"] == LEADERSHIP_TITLE:
            text = f"{LEADERSHIP_NOTE}\n\n{text}"
        pages = sec["first"] if sec["first"] == sec["last"] else f"{sec['first']}-{sec['last']}"
        label = f"{sec['number']} {sec['title']}".strip()
        record = {
            "url": SOURCE_URL,
            "title": f"{DOC_NAME}: {label} (p. {pages})",
            "fetched_at": now,
            "text": text,
        }
        path = OUT_DIR / f"{DOC_ID}-{i:03d}.json"
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        written.append((len(text), record["title"]))

    print(f"Wrote {len(written)} section files, {sum(n for n, _ in written)} characters in total")
    print("\nLongest sections:")
    for n, title in sorted(written, reverse=True)[:8]:
        print(f"  {n:6d}  {title}")


if __name__ == "__main__":
    main()