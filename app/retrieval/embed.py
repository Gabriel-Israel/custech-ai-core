import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()

EMBED_MODEL = os.getenv("EMBED_MODEL", "minilm").strip().lower()   # "minilm" or "bge-small"
BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@lru_cache(maxsize=1)
def _model():
    if EMBED_MODEL == "minilm":
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
        return DefaultEmbeddingFunction()
    if EMBED_MODEL == "bge-small":
        from fastembed import TextEmbedding
        return TextEmbedding("BAAI/bge-small-en-v1.5")
    raise SystemExit(f"Unknown EMBED_MODEL: {EMBED_MODEL}")


def embed_passages(texts: list[str]) -> list[list[float]]:
    if EMBED_MODEL == "minilm":
        return [v.tolist() for v in _model()(texts)]
    return [v.tolist() for v in _model().embed(texts)]


def embed_query(text: str) -> list[float]:
    if EMBED_MODEL == "bge-small":
        text = BGE_QUERY_PREFIX + text
    return embed_passages([text])[0]