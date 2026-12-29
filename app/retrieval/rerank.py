import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()

RERANK = os.getenv("RERANK", "off").strip().lower() == "on"
RERANK_POOL = 20   # how many passages the reranker rereads


@lru_cache(maxsize=1)
def _model():
    from fastembed.rerank.cross_encoder import TextCrossEncoder
    return TextCrossEncoder("Xenova/ms-marco-MiniLM-L-6-v2")


def rerank(query: str, hits: list[dict]) -> list[dict]:
    docs = [h["text"] if h["text"].startswith(h["title"]) else f"{h['title']}\n\n{h['text']}"
            for h in hits]
    scores = list(_model().rerank(query, docs))
    order = sorted(range(len(hits)), key=lambda i: scores[i], reverse=True)
    return [hits[i] for i in order]