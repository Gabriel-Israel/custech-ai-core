import sys

from app.generation.llm import LLMUnavailable, generate, llm_enabled
from app.generation.prompt import TOP_K, build_messages, clean_body
from app.retrieval.search import search

SNIPPET_CHARS = 320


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


def ask(question: str, use_llm: bool = True) -> dict:
    """Returns {"mode": "answer" | "search", "answer": str | None, "notice": str | None, "sources": [...]}."""
    question = question.strip()
    hits = search(question, n_results=TOP_K)
    sources = make_sources(hits)

    if use_llm and llm_enabled():
        try:
            text = generate(build_messages(question, hits))
            return {"mode": "answer", "answer": text, "notice": None, "sources": sources}
        except LLMUnavailable as e:
            notice = (f"The AI writer is unavailable right now ({e}). "
                      "Showing the most relevant passages instead.")
            return {"mode": "search", "answer": None, "notice": notice, "sources": sources}

    return {"mode": "search", "answer": None, "notice": None, "sources": sources}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    use_llm = "--search-only" not in args
    question = " ".join(a for a in args if a != "--search-only") or input("Question: ")
    result = ask(question, use_llm)

    print(f"\nMode: {result['mode']}\n")
    if result["notice"]:
        print(result["notice"], "\n")
    if result["answer"]:
        print(result["answer"], "\n")
    print("Sources:")
    for s in result["sources"]:
        print(f"  [{s['n']}] {s['title']}  ({s['status']})")
        print(f"      {s['url']}")