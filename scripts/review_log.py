import json
import sys
from collections import Counter
from pathlib import Path

QUESTIONS = Path("logs/questions.jsonl")
FEEDBACK = Path("logs/feedback.jsonl")


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def norm(text: str) -> str:
    return " ".join(text.lower().split())


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    questions = read(QUESTIONS)
    feedback = read(FEEDBACK)
    by_id = {q["id"]: q for q in questions}

    print(f"Questions logged: {len(questions)}")
    for outcome, n in Counter(q["outcome"] for q in questions).most_common():
        print(f"  {outcome}: {n}")

    unanswered = Counter(norm(q["question"]) for q in questions if q["outcome"] == "no_answer")
    print("\nQuestions the bot could not answer (candidates for new knowledge):")
    for text, n in unanswered.most_common(25):
        print(f"  {n}x  {text}")
    if not unanswered:
        print("  (none)")

    down = [f for f in feedback if f["rating"] == "down"]
    print(f"\nFeedback: {len(feedback) - len(down)} helpful, {len(down)} not helpful")
    for f in down:
        q = by_id.get(f["id"], {})
        print(f"  Q: {q.get('question', '(question not found)')}")
        print(f"     comment: {f.get('comment') or '(none)'}")


if __name__ == "__main__":
    main()