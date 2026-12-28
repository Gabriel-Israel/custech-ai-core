import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pdfplumber

sys.stdout.reconfigure(encoding="utf-8")

PDF_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/pdfs/computing_course_structure.pdf")
OUT_DIR = Path("data/raw")

DOC_ID = "computing-curriculum-2025-2026"
SOURCE_URL = "computing-curriculum-2025-2026.pdf"
DOC_NAME = "CUSTECH Computing Curriculum 2025-2026"
FACULTY = "Faculty of Computing and Informatics"
TOL = {"text_x_tolerance": 1.5}

# PDF page ranges for each department (page numbers as in the PDF)
PROGRAMMES = [
    (2, 5, "Computer Science", "csc"),
    (6, 9, "Cyber Security Science", "cyb"),
    (10, 13, "Software Engineering", "swe"),
    (14, 17, "Information Technology", "ift"),
    (18, 21, "Library and Information Science", "lis"),
]

HEADING_RE = re.compile(
    r"(\d)00\s*LEVEL\s*[\u2013\u2014-]?\s*(FIRST|SECOND)\s*S\w*\s*(?:\(([^)]*)\))?", re.I)
CODE_RE = re.compile(r"^(?:[A-Z]{3,4}-)?[A-Z]{3}\d{3}$")
ELECTIVE_RE = re.compile(r"(?i)^(elective.*?required\)?\.?)\s*(.*)$")


def clean(cell: str | None) -> str:
    return " ".join((cell or "").split())


def parse_table(rows: list[list[str | None]], where: str, warnings: list[str]) -> dict:
    compulsory, electives = [], []
    printed_total = None
    elective_required = None
    for raw in rows[1:]:                      # row 0 is the header
        cells = [clean(c) for c in raw]
        if len(cells) != 4 or not any(cells):
            continue
        code, title, units, status = cells

        if (title.lower().startswith("total") and not code) or (code.lower() == "total" and not title):
            printed_total = int(units) if units.isdigit() else None
            continue

        m = ELECTIVE_RE.match(code)
        if m:                                  # an "Elective ... required" note, maybe glued to a course code
            note, code = m.group(1), m.group(2)
            nums = re.findall(r"\d+", note)
            elective_required = int(nums[0]) if nums else None
            if not code and not title:
                continue

        code = re.sub(r"\s+", "", code)
        if not CODE_RE.match(code):
            warnings.append(f"{where}: odd course code '{code}'")
        if not units.isdigit() or status not in ("C", "E"):
            warnings.append(f"{where}: odd row {cells}")
            continue
        course = {"code": code, "title": title, "units": int(units)}
        (electives if status == "E" else compulsory).append(course)

    return {"compulsory": compulsory, "electives": electives,
            "printed_total": printed_total, "elective_required": elective_required}


def render(programme: str, level: str, semester: str, label: str, t: dict) -> str:
    lines = [f"{programme} (BSc), {level} Level, {semester} Semester, curriculum 2025-2026, {FACULTY}."]
    if "CCMAS" in label.upper():
        lines.append("Curriculum label in the document: CCMAS.")
    lines.append("Compulsory courses:")
    for c in t["compulsory"]:
        lines.append(f"{c['code']} {c['title']} ({c['units']} units)")
    if t["electives"]:
        if t["elective_required"]:
            lines.append(f"Electives: {t['elective_required']} credit units required. Elective courses:")
        else:
            lines.append("Courses marked E (elective) in the curriculum:")
        for c in t["electives"]:
            lines.append(f"{c['code']} {c['title']} ({c['units']} units)")
    if t["printed_total"] is not None:
        lines.append(f"Total credit units as printed in the curriculum: {t['printed_total']}.")
    return "\n".join(lines)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob(f"{DOC_ID}-*.json"):
        old.unlink()
    now = datetime.now(timezone.utc).isoformat()

    warnings: list[str] = []
    total_mismatch: list[str] = []
    by_code: dict[str, dict[int, set[str]]] = defaultdict(lambda: defaultdict(set))
    written = 0

    with pdfplumber.open(PDF_PATH) as pdf:
        for first, last, programme, short in PROGRAMMES:
            for page_no in range(first, last + 1):
                page = pdf.pages[page_no - 1]
                text = page.extract_text(x_tolerance=1.5) or ""
                headings = [m for m in (HEADING_RE.search(ln) for ln in text.splitlines()) if m]
                tables = page.extract_tables(TOL)
                if len(headings) != len(tables):
                    warnings.append(f"page {page_no}: {len(headings)} headings but {len(tables)} tables")
                for h, table in zip(headings, tables):
                    level = f"{h.group(1)}00"
                    semester = "First" if h.group(2).upper() == "FIRST" else "Second"
                    label = h.group(3) or ""
                    where = f"{programme} {level} {semester} (page {page_no})"
                    t = parse_table(table, where, warnings)

                    for c in t["compulsory"] + t["electives"]:
                        by_code[c["code"]][c["units"]].add(programme)

                    c_sum = sum(c["units"] for c in t["compulsory"])
                    e_sum = sum(c["units"] for c in t["electives"])
                    expected = c_sum + (t["elective_required"] if t["elective_required"] else e_sum)
                    if t["printed_total"] is not None and t["printed_total"] != expected:
                        total_mismatch.append(
                            f"{where}: printed total {t['printed_total']}, courses add up to {expected}")

                    record = {
                        "url": SOURCE_URL,
                        "title": f"{DOC_NAME}: {programme} {level} Level {semester} Semester",
                        "fetched_at": now,
                        "text": render(programme, level, semester, label, t),
                    }
                    name = f"{DOC_ID}-{short}-{level}-{semester.lower()}.json"
                    (OUT_DIR / name).write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
                    written += 1

    scope = (
        f"The curriculum document in the knowledge base is the 2025-2026 undergraduate curriculum of the "
        f"{FACULTY}. It covers five departments: Computer Science, Cyber Security Science, Software "
        "Engineering, Information Technology, and Library and Information Science, with the course list "
        "for each level (100 to 400) and semester. Course lists for other faculties are not available yet."
    )
    (OUT_DIR / f"{DOC_ID}-00.json").write_text(json.dumps({
        "url": SOURCE_URL,
        "title": f"{DOC_NAME}: what it covers",
        "fetched_at": now,
        "text": scope,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Wrote {written} semester entries plus 1 scope entry to {OUT_DIR}/")
    print(f"\nPrinted totals that do not match the courses listed: {len(total_mismatch)}")
    for m in total_mismatch:
        print("  -", m)
    print(f"\nParsing warnings: {len(warnings)}")
    for w in warnings:
        print("  -", w)

    clashes = {code: units for code, units in by_code.items() if len(units) > 1}
    print(f"\nCourse codes whose credit units differ between departments: {len(clashes)}")
    for code, units in sorted(clashes.items()):
        detail = "; ".join(f"{u} units in {', '.join(sorted(p))}" for u, p in sorted(units.items()))
        print(f"  - {code}: {detail}")


if __name__ == "__main__":
    main()