import json
from pathlib import Path

import chromadb

CHUNKS_FILE = Path("data/processed/chunks.json")
DB_DIR = "chroma_db"
COLLECTION = "custech_web"
BATCH_SIZE = 64


def get_client() -> chromadb.PersistentClient:
    return chromadb.PersistentClient(path=DB_DIR)


def build_index() -> None:
    chunks = json.loads(CHUNKS_FILE.read_text(encoding="utf-8"))
    client = get_client()

    try:
        client.delete_collection(COLLECTION)   # rebuild from scratch
    except Exception:
        pass
    collection = client.create_collection(
        name=COLLECTION,
        metadata={"hnsw:space": "cosine"},     # similarity = 1 - distance
    )

    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start:start + BATCH_SIZE]
        collection.add(
            ids=[c["chunk_id"] for c in batch],
            documents=[f"{c['title']}\n\n{c['text']}" for c in batch],
            metadatas=[
                {
                    "url": c["url"],
                    "title": c["title"],
                    "fetched_at": c["fetched_at"],
                    "status": c["status"],
                }
                for c in batch
            ],
        )
        print(f"Indexed {min(start + BATCH_SIZE, len(chunks))}/{len(chunks)}")

    print(f"Done. {collection.count()} chunks in '{COLLECTION}' at {DB_DIR}/")


if __name__ == "__main__":
    build_index()