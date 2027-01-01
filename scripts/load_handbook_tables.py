"""Rebuild the handbook's tables and long lists as whole entries. Run AFTER load_pdf.py."""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pdfplumber

sys.stdout.reconfigure(encoding="utf-8")

PDF_PATH = Path("data/pdfs/student-handbook.pdf")
OUT_DIR = Path("data/raw")
DOC_ID = "student-handbook-2025"
DOC_NAME = "CUSTECH Student Handbook 2025"
SOURCE_URL = "student-handbook-2025.pdf"

# Sections that load_pdf.py cuts into pieces; this script replaces them
REPLACED = ["4.3", "5.1.11", "7.3.1", "7.3.2", "7.3.3", "7.6.1.1"]

HEADER = "Confluence University of Science and Technology, Osara"
FOOTER_RE = re.compile(r"^Student Handbook\s+\S+\s+Second Edition 2025$")
ITEM_RE = re.compile(r"^(\d{1,2}\.|[ivx]{1,5}\.)\s")


def clean(cell) -> str:
    return " ".join((cell or "").split())


def between(text: str, start: str, end: str) -> str:
    i = text.find(start)
    j = text.find(end, i + len(start))
    if i < 0 or j < 0:
        raise SystemExit(f"Could not find the text between '{start}' and '{end}'")
    return text[i + len(start):j]


def list_items(block: str) -> list[str]:
    """Join wrapped lines so that each numbered item is one line."""
    items: list[str] = []
    for line in (ln.strip() for ln in block.splitlines()):
        if not line:
            continue
        if ITEM_RE.match(line):
            items.append(line)
        elif items:
            items[-1] += " " + line
    return items


def main() -> None:
    with pdfplumber.open(PDF_PATH) as pdf:
        lines, offence_rows, dress_rows = [], [], []
        grade_rows, class_rows = [], []
        for page in pdf.pages[8:]:            # skip cover, contents and anthems
            for ln in (page.extract_text(x_tolerance=1.5) or "").splitlines():
                ln = ln.strip()
                if ln != HEADER and not FOOTER_RE.match(ln):
                    lines.append(ln)
            for table in page.extract_tables({"text_x_tolerance": 1.5}):
                rows = [[clean(c) for c in r] for r in table]
                head = " ".join(rows[0]).upper()
                if "OFFENCE" in head or rows[0][0].isdigit():
                    if len(rows[0]) == 3:
                        offence_rows += rows
                elif head.startswith("CATEGORY NATURE"):
                    dress_rows = rows[1:]
                elif head.startswith("SCORE (MARKS)"):
                    grade_rows = rows[1:]
                elif head.startswith("CGPA CLASS"):
                    class_rows = rows[1:]
    text = "\n".join(lines)

    entries: list[tuple[str, str, list[str]]] = []   # (file name, title, lines)

    # Exam offences: one entry per group, plus one per offence
    groups: dict[str, list[tuple[str, str, str]]] = {}
    group = ""
    for number, offence, penalty in offence_rows:
        if number.upper().startswith("OFFENCES"):
            group = number.lower().replace("offences ", "")
        elif number.isdigit():
            groups.setdefault(group, []).append((number, offence, penalty))
    for group, rows in groups.items():
        body = [f"All examination offences {group} and their penalties ({len(rows)} offences):"]
        body += [f"{n}. {o} Penalty: {p}" for n, o, p in rows]
        entries.append((f"offences-{group.split()[0]}",
                        f"5.1.11 All examination offences {group} (p. 16-18)", body))
        for n, o, p in rows:
            entries.append((f"offence-{group.split()[0]}-{int(n):02d}",
                            f"5.1.11 Examination offence {group} no. {n} (p. 16-18)",
                            [f"Examination offence {group}: {o}", f"Penalty: {p}"]))

    # Dress code
    accept = between(text, "7.3.1 Acceptable Dress Code", "7.3.2 Unacceptable Wears")
    male = between(accept, "Male Students Should Note that:", "Female Students Should Note that:")
    female = accept.split("Female Students Should Note that:")[1]
    unacceptable = between(text, "7.3.2 Unacceptable Wears", "7.3.3 Punishment for Offenders")
    for key, title, block in [
        ("dress-male", "7.3.1 Acceptable dress code for male students (p. 34)", male),
        ("dress-female", "7.3.1 Acceptable dress code for female students (p. 34)", female),
        ("dress-banned", "7.3.2 Unacceptable wears for students (p. 34-35)", unacceptable),
    ]:
        items = list_items(block)
        entries.append((key, title, [f"{title.split(' (')[0][6:]} ({len(items)} items):"] + items))
    entries.append(("dress-penalties", "7.3.3 Penalties for improper dressing (p. 35)",
                    ["Penalties for improper dressing:"] + [f"{c}: {n} Penalty: {p}" for c, n, p in dress_rows]))

    # Hostel rules
    hostel = between(text, "7.6.1.1 Rules and Regulations Guiding Hostel Accommodation", "7.6.2 Use of Electrical")
    rules = list_items(hostel)
    entries.append(("hostel-rules", "7.6.1.1 All hostel rules and regulations (p. 36-37)",
                    [f"Rules and regulations guiding hostel accommodation ({len(rules)} rules):"] + rules))

    # Grading and degree classes
    entries.append(("grading", "5.2.7 Grading system (p. 22)",
                    ["Grading system: the score or marks needed for each grade, such as an A:"] + [f"{s} marks: grade {g}, grade point {pt}, {r}" for s, g, pt, r in grade_rows]))
    entries.append(("degree-class", "5.2.9 Degree classification (p. 24)",
                    ["Class of degree: the grade point average (CGPA) needed, such as for First Class:"] + [f"CGPA {c}: {d}" for c, d in class_rows]))

    # Matriculation, including the whole oath
    matric = between(text, "4.3 MATRICULATION", "4.3.1 Matriculation Numbers")
    entries.append(("matriculation", "4.3 Matriculation and the matriculation oath (p. 10)",
                    ["Matriculation and the full matriculation oath:"]
                    + [ln for ln in matric.splitlines() if ln]))
    
    # Anthems: one entry per page, keeping the line breaks
    with pdfplumber.open(PDF_PATH) as pdf:
        for key, page_no, name, label in [("anthem-national", 7, "National Anthem", "vii"),
                                          ("anthem-custech", 8, "CUSTECH Anthem", "viii")]:
            raw = pdf.pages[page_no - 1].extract_text(x_tolerance=1.5) or ""
            body = [ln.strip() for ln in raw.splitlines()
                    if ln.strip() and ln.strip() != HEADER and not FOOTER_RE.match(ln.strip())]
            entries.append((key, f"{name}, full text (p. {label})", [f"{name}:"] + body))

    # Write the new entries, then remove the fragmented versions
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob(f"{DOC_ID}-table-*.json"):
        old.unlink()
    removed = 0
    prefixes = tuple(f"{DOC_NAME}: {n} " for n in REPLACED)
    for path in OUT_DIR.glob(f"{DOC_ID}-*.json"):
        if json.loads(path.read_text(encoding="utf-8"))["title"].startswith(prefixes):
            path.unlink()
            removed += 1
    now = datetime.now(timezone.utc).isoformat()
    for name, title, body in entries:
        record = {"url": SOURCE_URL, "title": f"{DOC_NAME}: {title}",
                  "fetched_at": now, "text": "\n".join(body)}   # no blank lines: stays one chunk
        (OUT_DIR / f"{DOC_ID}-table-{name}.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    print("Offences:", ", ".join(f"{g}: {len(r)}" for g, r in groups.items()))
    print(f"Dress code: male {len(list_items(male))}, female {len(list_items(female))}, "
          f"unacceptable {len(list_items(unacceptable))}, penalty categories {len(dress_rows)}")
    print(f"Hostel rules: {len(rules)}")
    print(f"Grades: {len(grade_rows)}, degree classes: {len(class_rows)}")
    print(f"Wrote {len(entries)} entries, removed {removed} fragmented section files")


if __name__ == "__main__":
    main()
