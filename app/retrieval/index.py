import json
from pathlib import Path

import chromadb

from app.retrieval.embed import EMBED_MODEL, embed_passages

CHUNKS_FILE = Path("data/processed/chunks.json")
DB_DIR = "chroma_db"
COLLECTION = f"custech_{EMBED_MODEL}"   # one collection per model, so they don't mix
BATCH_SIZE = 64


def get_client() -> chromadb.PersistentClient:
    return chromadb.PersistentClient(path=DB_DIR)


def build_index() -> None:
    chunks = json.loads(CHUNKS_FILE.read_text(encoding="utf-8"))
    client = get_client()
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass
    collection = client.create_collection(name=COLLECTION, metadata={"hnsw:space": "cosine"})

    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start:start + BATCH_SIZE]
        documents = [f"{c['title']}\n\n{c['text']}" for c in batch]
        collection.add(
            ids=[c["chunk_id"] for c in batch],
            documents=documents,
            embeddings=embed_passages(documents),
            metadatas=[{k: c[k] for k in ("url", "title", "fetched_at", "status")} for c in batch],
        )
        print(f"Indexed {min(start + BATCH_SIZE, len(chunks))}/{len(chunks)}")
    print(f"Done. {collection.count()} chunks in '{COLLECTION}'")


if __name__ == "__main__":
    build_index()