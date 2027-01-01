"""2026/2027 UTME (JAMB) entry requirements: one entry per programme and faculty, plus an overview."""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pdfplumber

sys.stdout.reconfigure(encoding="utf-8")

PDF_PATH = Path("data/pdfs/CUSTECH_2026-2027_Admission_Requirements.pdf")
OUT_DIR = Path("data/raw")
DOC_ID = "admission-requirements-2026-2027"
DOC_NAME = "CUSTECH 2026/2027 UTME (JAMB) Admission Requirements"

# Rules that apply to every programme (they are not columns in the table)
UTME_RULE = "Use of English is compulsory in UTME (JAMB) for every course, plus three other subjects."
OLEVEL_RULE = ("O'Level: at least 5 credits, which must include English Language and Mathematics, "
               "together with the course's subjects.")
GUARANTEE = ("Meeting the cut-off mark does not automatically guarantee admission: programme quota, "
             "carrying capacity and admission policies also apply.")

# Differences found between this document and other official sources
NOTES = {
    "Architecture": "Note: the university website page lists the Architecture cut-off as 180, while "
                    "this document lists 160. Confirm with the Admissions Office.",
    "Law": "Note: the table's UTME wording for this course adds up to more than four subjects. "
           "Confirm the combination with the JAMB brochure or Admissions Office.",
    "Urban & Regional Planning": "Note: the table's UTME wording for this course adds up to more than "
                                 "four subjects. Confirm with the JAMB brochure or Admissions Office.",
}


def clean(cell: str | None) -> str:
    text = " ".join((cell or "").split())
    if text in ("—", "-", "–", ""):
        return "none listed"
    text = re.sub(r"\bTD\b", "Technical Drawing", text)
    return re.sub(r",(?=\S)", ", ", text).replace("FineArt", "Fine Art")


def main() -> None:
    rows = []
    with pdfplumber.open(PDF_PATH) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables({"text_x_tolerance": 1.5}):
                rows += [[clean(c) for c in r] for r in table if (r[0] or "").strip().isdigit()]
    numbers = [int(r[0]) for r in rows]
    if numbers != list(range(1, len(rows) + 1)):
        raise SystemExit(f"Row numbers are not continuous: {numbers}")

    entries: list[tuple[str, str, list[str]]] = []
    faculties: dict[str, list[tuple[str, str]]] = {}
    for number, faculty, programme, core, options, ol_core, ol_options, cutoff in rows:
        faculties.setdefault(faculty, []).append((programme, cutoff))
        body = [
            f"{programme}: minimum UTME cut-off mark is {cutoff}.",
            f"{programme} is a course offered at CUSTECH in {faculty}. JAMB and UTME mean the same here.",
            UTME_RULE,
            f"UTME core subjects listed: {core}. UTME options: {options}.",
            OLEVEL_RULE,
            f"O'Level subjects listed for this course: {ol_core}. Other O'Level options: {ol_options}.",
            GUARANTEE,
        ]
        if programme in NOTES:
            body.append(NOTES[programme])
        entries.append((f"programme-{int(number):02d}", programme, body))

    for i, (faculty, items) in enumerate(faculties.items(), start=1):
        body = [f"Courses offered in {faculty} at CUSTECH ({len(items)}), with JAMB (UTME) cut-off marks:"]
        body += [f"{p}: {c}" for p, c in items]
        entries.append((f"faculty-{i}", f"All courses in {faculty}", body))

    overview = [f"CUSTECH admission table: {len(faculties)} faculties or colleges and "
                f"{len(rows)} courses (programmes)."]
    overview += [f"{f} ({len(items)}): " + "; ".join(p for p, _ in items)
                 for f, items in faculties.items()]
    entries.append(("overview", "All faculties, colleges and courses at CUSTECH", overview))
    entries.append(("general", "General UTME (JAMB) and O'Level requirements",
                    ["General admission requirements for all courses:", UTME_RULE, OLEVEL_RULE, GUARANTEE]))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob(f"{DOC_ID}-*.json"):
        old.unlink()
    now = datetime.now(timezone.utc).isoformat()
    for name, title, body in entries:
        record = {"url": f"{DOC_ID}.pdf", "title": f"{DOC_NAME}: {title}",
                  "fetched_at": now, "text": "\n".join(body)}   # no blank lines: stays one chunk
        (OUT_DIR / f"{DOC_ID}-{name}.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"{len(rows)} courses in {len(faculties)} faculties/colleges; wrote {len(entries)} entries")
    for f, items in faculties.items():
        print(f"  {len(items):2d}  {f}")


if __name__ == "__main__":
    main()
