import sys

from app.retrieval.search import search

TOP_K = 5

SYSTEM_PROMPT = """You are CUSTECH Bot, an information assistant for Confluence University of Science and Technology (CUSTECH), Osara.

Rules:
1. Answer ONLY from the numbered SOURCES provided below the question. Do not use outside knowledge about CUSTECH, other universities, or Nigerian admission policy.
2. If the sources do not contain the answer, say so plainly and tell the student to contact the relevant office or check the official portal (https://eportal.custech.edu.ng/) or website (https://custech.edu.ng/). Never guess, and never invent fees, dates, names or requirements.
3. Cite the sources you used by number, like [1] or [2].
4. If one source is marked as an original calendar and another gives adjusted dates, use the adjusted dates and say they were adjusted.
5. For dates, deadlines and fees, remind the student to confirm with the official channel, because information may have changed since it was fetched.
6. You are not an official source of decisions or policy. Never ask for or accept passwords or personal records.
7. Be brief and clear. Reply in the language the student writes in."""


def build_messages(question: str, hits: list[dict]) -> list[dict]:
    blocks = []
    for n, h in enumerate(hits, start=1):
        header = f"[{n}] (status: {h['status']}; fetched: {h['fetched_at'][:10]}; url: {h['url']})"
        blocks.append(f"{header}\n{h['text']}")
    sources = "\n\n".join(blocks)
    user = f"QUESTION: {question}\n\nSOURCES:\n\n{sources}"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    question = " ".join(sys.argv[1:]) or input("Question: ")
    for m in build_messages(question, search(question, n_results=TOP_K)):
        print(f"--- {m['role'].upper()} ---\n{m['content']}\n")