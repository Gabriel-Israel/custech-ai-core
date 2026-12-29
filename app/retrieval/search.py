import json
import re
import sys
from functools import lru_cache
from app.retrieval.embed import embed_query
from rank_bm25 import BM25Okapi
from app.retrieval.rerank import RERANK, RERANK_POOL, rerank
from app.retrieval.index import CHUNKS_FILE, COLLECTION, get_client

POOL = 30      # candidates taken from each search before merging
RRF_K = 60     # standard constant for reciprocal rank fusion
RESERVE = 2    # top results of each search that are always kept near the top

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "of", "to", "in", "on", "for",
    "and", "or", "what", "when", "who", "how", "do", "does", "did", "i", "my",
    "me", "can", "at", "be", "by", "it", "with", "that", "this", "from", "as",
}


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9']+", text.lower()) if t not in STOPWORDS]


@lru_cache(maxsize=1)
def load_bm25():
    chunks = json.loads(CHUNKS_FILE.read_text(encoding="utf-8"))
    # same text that gets embedded: title + chunk text
    corpus = [tokenize(f"{c['title']} {c['text']}") for c in chunks]
    return BM25Okapi(corpus), chunks


@lru_cache(maxsize=1)
def get_collection():
    return get_client().get_collection(COLLECTION)


def dense_hits(query: str, n: int) -> list[dict]:
    res = get_collection().query(query_embeddings=[embed_query(query)], n_results=n)
    return [
        {"chunk_id": i, "text": d, "url": m["url"], "title": m["title"],
         "status": m["status"], "fetched_at": m["fetched_at"],
         "score": round(1 - dist, 3)}
        for i, d, m, dist in zip(
            res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]
        )
    ]


def keyword_hits(query: str, n: int) -> list[dict]:
    bm25, chunks = load_bm25()
    scores = bm25.get_scores(tokenize(query))
    order = sorted(range(len(chunks)), key=lambda i: scores[i], reverse=True)[:n]
    return [
        {"chunk_id": chunks[i]["chunk_id"], "text": chunks[i]["text"],
         "url": chunks[i]["url"], "title": chunks[i]["title"],
         "status": chunks[i]["status"], "fetched_at": chunks[i]["fetched_at"],
         "score": 0.0}
        for i in order if scores[i] > 0
    ]


def fuse(result_lists: list[list[dict]]) -> list[dict]:
    """Reciprocal rank fusion: a chunk ranked high in either list rises."""
    fused: dict[str, float] = {}
    best: dict[str, dict] = {}
    for hits in result_lists:
        for rank, h in enumerate(hits, start=1):
            fused[h["chunk_id"]] = fused.get(h["chunk_id"], 0) + 1 / (RRF_K + rank)
            if h["chunk_id"] not in best or h["score"] > best[h["chunk_id"]]["score"]:
                best[h["chunk_id"]] = h
    order = sorted(fused, key=fused.get, reverse=True)
    protected = {h["chunk_id"] for hits in result_lists for h in hits[:RESERVE]}
    order = [i for i in order if i in protected] + [i for i in order if i not in protected]
    return [best[i] for i in order]


def search(query: str, n_results: int = 4, mode: str = "hybrid") -> list[dict]:
    dense = dense_hits(query, POOL)
    if mode == "dense":
        return dense[:n_results]
    merged = fuse([dense, keyword_hits(query, POOL)])
    if RERANK:
        merged = rerank(query, merged[:RERANK_POOL])
    return merged[:n_results]

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    mode = "dense" if "--dense" in args else "hybrid"
    query = " ".join(a for a in args if a != "--dense") or input("Question: ")
    print(f"\nQuestion: {query}   [{mode}]\n")
    for rank, h in enumerate(search(query, mode=mode), start=1):
        snippet = h["text"].replace("\n", " ")[:260]
        print(f"{rank}. dense_score={h['score']}  [{h['status']}]  {h['chunk_id']}")
        print(f"   {h['url']}")
        print(f"   {snippet}...\n")