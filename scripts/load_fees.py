import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pdfplumber

sys.stdout.reconfigure(encoding="utf-8")

PDF_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/pdfs/Custech_Fee_Schedule.pdf")
OUT_DIR = Path("data/raw")

DOC_ID = "fee-schedule-2025-2026"
SOURCE_URL = "fee-schedule-2025-2026.pdf"
DOC_NAME = "CUSTECH Fee Schedule 2025/2026"
SESSION = "2025/2026"
CAUTION = ("Fees for the 2026/2027 session may be different: confirm the current amount "
           "with the Bursar's office before paying.")

AMOUNT_RE = re.compile(r"^\d{1,3}(,\d{3})+$")
HEADER_RE = re.compile(r"(\d{3})\s*Level\s+(Indigene|Non-Indigene)", re.I)


def clean(cell: str | None) -> str:
    return " ".join((cell or "").split())


def money(value: str) -> str | None:
    """'188,600' -> '₦188,600'; '-' -> None."""
    return None if value in ("-", "") else f"\u20a6{value}"


def main() -> None:
    with pdfplumber.open(PDF_PATH) as pdf:
        table = pdf.pages[0].extract_tables({"text_x_tolerance": 1.5})[0]

    header = [clean(c) for c in table[0]]
    columns: dict[int, tuple[str, str]] = {}      # column index -> (level, category)
    for idx, name in enumerate(header):
        m = HEADER_RE.search(name)
        if m:
            columns[idx] = (m.group(1), m.group(2).title())
    if len(columns) != 12:
        raise SystemExit(f"Expected 12 fee columns, found {len(columns)}: {header}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob(f"{DOC_ID}-*.json"):
        old.unlink()
    now = datetime.now(timezone.utc).isoformat()

    warnings: list[str] = []
    programmes: list[str] = []
    six_hundred: list[str] = []

    for row in table[1:]:
        cells = [clean(c) for c in row]
        if not cells[1]:
            continue
        sn, name = cells[0], cells[1]
        levels: dict[str, dict[str, str | None]] = {}
        for idx, (level, category) in columns.items():
            value = cells[idx]
            if value != "-" and not AMOUNT_RE.match(value):
                warnings.append(f"{name}: unexpected value '{value}' in {level} Level {category}")
            levels.setdefault(level, {})[category] = money(value)

        lines = [f"School fees for {name} in the {SESSION} session, from the official fee schedule."]
        missing = []
        for level in sorted(levels):
            ind, non = levels[level]["Indigene"], levels[level]["Non-Indigene"]
            if ind is None and non is None:
                missing.append(f"{level} Level")
                continue
            lines.append(f"{level} Level: Indigene {ind or 'not listed'}; Non-Indigene {non or 'not listed'}")
        if missing:
            lines.append("The schedule shows no fee (-) for: " + ", ".join(missing) + ".")
        lines.append(CAUTION)

        record = {
            "url": SOURCE_URL,
            "title": f"{DOC_NAME}: {name}",
            "fetched_at": now,
            "text": "\n".join(lines),     # no blank lines, so the chunker keeps it as one chunk
        }
        n = int(sn) if sn.isdigit() else len(programmes) + 1
        (OUT_DIR / f"{DOC_ID}-{n:02d}.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        programmes.append(name)
        if any(levels.get("600", {}).values()):
            six_hundred.append(name)

    guide = (
        f"The {SESSION} fee schedule lists school fees for {len(programmes)} programmes. "
        "For each programme the fee depends on the student's level (100 to 600 Level, where the "
        "programme has that level) and on whether the student is an Indigene or a Non-Indigene. "
        "To give a fee you need the programme, the level and the student's category. "
        "The schedule does not itemise what the fee covers. "
        + CAUTION
    )
    (OUT_DIR / f"{DOC_ID}-00.json").write_text(json.dumps({
        "url": SOURCE_URL,
        "title": f"{DOC_NAME}: how the fees are organised",
        "fetched_at": now,
        "text": guide,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Wrote {len(programmes)} programme entries plus 1 guide entry to {OUT_DIR}/")
    if warnings:
        print("\nWARNINGS:")
        for w in warnings:
            print("  -", w)
    else:
        print("All amounts matched the expected format.")


if __name__ == "__main__":
    main()