import json
import sys
import os
from pathlib import Path

from app.retrieval.search import search

QUESTIONS_FILE = Path(os.getenv("QUESTIONS_FILE", "tests/questions.json"))
TOP_K = 5


def squash(s: str) -> str:
    """Lowercase and collapse all whitespace, so line breaks don't break matching."""
    return " ".join(s.lower().split())


def is_hit(hit: dict, q: dict) -> bool:
    wanted = q["contains"] if isinstance(q["contains"], list) else [q["contains"]]
    if not any(squash(w) in squash(hit["text"]) for w in wanted):
        return False
    if q.get("url") and hit["url"] != q["url"]:
        return False
    return True


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    mode = "dense" if "--dense" in sys.argv else "hybrid"
    print(f"Mode: {mode}\n")
    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))

    ranks: list[int | None] = []
    answerable_top1: list[float] = []
    unanswerable_top1: list[float] = []

    for q in questions:
        hits = search(q["question"], n_results=TOP_K, mode=mode)
        top1 = hits[0]["score"]

        if not q.get("contains"):
            unanswerable_top1.append(top1)
            print(f"no-answer  top1={top1:.3f}  {q['id']}  {q['question']}")
            continue

        rank = next((i for i, h in enumerate(hits, 1) if is_hit(h, q)), None)
        ranks.append(rank)
        answerable_top1.append(top1)
        label = f"rank {rank}" if rank else "MISS"
        print(f"{label:9}  top1={top1:.3f}  {q['id']}  {q['question']}")
        if rank != 1:
            print(f"           top result was: {hits[0]['chunk_id']}")

    n = len(ranks)
    print(f"\nAnswerable questions: {n}")
    for k in (1, 3, TOP_K):
        found = sum(1 for r in ranks if r is not None and r <= k)
        print(f"  hit@{k}: {found}/{n} = {found / n:.0%}")
    if unanswerable_top1:
        print(f"\nLowest top-1 score on answerable questions: {min(answerable_top1):.3f}")
        print(f"Highest top-1 score on unanswerable questions: {max(unanswerable_top1):.3f}")
        print("If the second number is higher, a score threshold alone can't tell them apart.")


if __name__ == "__main__":
    main()