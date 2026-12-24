import json
import sys
import time
from pathlib import Path

from app.generation.answer import ask

QUESTIONS = Path("tests/answer_questions.json")
PAUSE = 6   # seconds between model calls, to stay inside the free-tier rate limit


def check(answer: str, q: dict) -> list[str]:
    text = answer.lower()
    problems = []
    for needed in q.get("all", []):
        if needed.lower() not in text:
            problems.append(f"missing '{needed}'")
    if q.get("any") and not any(w.lower() in text for w in q["any"]):
        problems.append(f"none of {q['any']} found")
    for banned in q.get("none", []):
        if banned.lower() in text:
            problems.append(f"contains '{banned}'")
    return problems


def cite_label(g: dict) -> str:
    return "".join(f"[{n}]" for n in g["numbers"]) + " " + g["title"]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("results/answers.txt")
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))

    report: list[str] = []
    flagged = 0
    for i, q in enumerate(questions):
        if i:
            time.sleep(PAUSE)
        r = ask(q["question"])
        if r["mode"] == "answer":
            problems = check(r["answer"], q)
        else:
            problems = [f"no model answer ({r['notice'] or 'model not configured'})"]
        status = "OK" if not problems else "REVIEW"
        flagged += bool(problems)

        print(f"{q['id']}  {status}  {q['question']}")
        for p in problems:
            print(f"      - {p}")

        report.append(f"=== {q['id']} [{status}] {q['question']}")
        report.append(r["answer"] or "(no model answer)")
        report.append("Cited: " + ("; ".join(cite_label(g) for g in r["sources"]) or "(none)"))
        if problems:
            report.append("Checks: " + "; ".join(problems))
        report.append("")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(report), encoding="utf-8")
    print(f"\n{len(questions) - flagged}/{len(questions)} passed the automatic checks.")
    print(f"Full answers saved to {out_path}")


if __name__ == "__main__":
    main()