import re
import sys

from app.generation.llm import LLMUnavailable, generate, llm_enabled
from app.generation.prompt import TOP_K, build_messages, clean_body
from app.retrieval.search import search

CANDIDATES = 12    # how many passages to consider
PER_TITLE = 2      # at most this many passages from one page or handbook section
SNIPPET_CHARS = 320
CITE_RE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")


def diversify(hits: list[dict], k: int = TOP_K, per_title: int = PER_TITLE) -> list[dict]:
    """Keep the best passages, but stop one page or section from filling every slot,
    so other sources (including ones that disagree) can reach the model."""
    chosen: list[dict] = []
    counts: dict[str, int] = {}
    for h in hits:
        key = h.get("title") or h["url"]
        if counts.get(key, 0) >= per_title:
            continue
        counts[key] = counts.get(key, 0) + 1
        chosen.append(h)
        if len(chosen) == k:
            break
    return chosen


def make_sources(hits: list[dict]) -> list[dict]:
    sources = []
    for n, h in enumerate(hits, start=1):
        body = " ".join(clean_body(h).split())
        sources.append({
            "n": n,
            "title": h.get("title") or h["url"],
            "url": h["url"],
            "status": h["status"],
            "read_on": (h.get("fetched_at") or "")[:10],
            "snippet": body[:SNIPPET_CHARS] + ("..." if len(body) > SNIPPET_CHARS else ""),
        })
    return sources


def cited_numbers(text: str) -> set[int]:
    nums: set[int] = set()
    for group in CITE_RE.findall(text):
        nums.update(int(x) for x in re.split(r"\s*,\s*", group))
    return nums


def group_sources(sources: list[dict]) -> list[dict]:
    """One entry per page or section, listing every passage number taken from it."""
    groups: dict[str, dict] = {}
    for s in sources:
        g = groups.setdefault(s["title"], {**s, "numbers": []})
        g["numbers"].append(s["n"])
    return list(groups.values())


def ask(question: str, use_llm: bool = True) -> dict:
    """Returns {"mode", "answer", "notice", "sources", "related"}.
    In answer mode, "sources" holds only the passages the answer cited."""
    question = question.strip()
    hits = diversify(search(question, n_results=CANDIDATES))
    sources = make_sources(hits)

    def result(mode, answer=None, notice=None, used=None):
        if used is None:
            shown, related = sources, []
        else:
            shown = [s for s in sources if s["n"] in used]
            related = [s for s in sources if s["n"] not in used]
        return {"mode": mode, "answer": answer, "notice": notice,
                "sources": group_sources(shown), "related": group_sources(related)}

    if use_llm and llm_enabled():
        try:
            text = generate(build_messages(question, hits))
            return result("answer", answer=text, used=cited_numbers(text))
        except LLMUnavailable as e:
            notice = (f"The AI writer is unavailable right now ({e}). "
                      "Showing the most relevant passages instead.")
            return result("search", notice=notice)

    return result("search")


def show(groups: list[dict]) -> None:
    for g in groups:
        nums = "".join(f"[{n}]" for n in g["numbers"])
        print(f"  {nums} {g['title']}  ({g['status']})")
        print(f"      {g['url']}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    use_llm = "--search-only" not in args
    question = " ".join(a for a in args if a != "--search-only") or input("Question: ")
    r = ask(question, use_llm)

    print(f"\nMode: {r['mode']}\n")
    if r["notice"]:
        print(r["notice"], "\n")
    if r["answer"]:
        print(r["answer"], "\n")
    print("Sources cited:" if r["mode"] == "answer" else "Sources:")
    if r["sources"]:
        show(r["sources"])
    else:
        print("  (none)")
    if r["related"]:
        print(f"\nOther passages that were searched but not cited: {len(r['related'])}")
        show(r["related"])