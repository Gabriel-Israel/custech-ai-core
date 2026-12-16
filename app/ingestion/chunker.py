import json
from pathlib import Path

RAW_DIR = Path("data/raw")
OUT_FILE = Path("data/processed/chunks.json")

MAX_CHARS = 800      # upper size of a chunk
MIN_CHARS = 60       # drop fragments shorter than this (buttons, stray labels)


def split_into_chunks(text: str, max_chars: int = MAX_CHARS) -> list[str]:
    """Group paragraphs together until a chunk reaches max_chars."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        if current and len(current) + len(para) + 2 > max_chars:
            chunks.append(current)
            current = para
        else:
            current = f"{current}\n\n{para}" if current else para
    if current:
        chunks.append(current)
    return chunks


def main() -> None:
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    all_chunks = []
    seen = set()

    for path in sorted(RAW_DIR.glob("*.json")):
        page = json.loads(path.read_text(encoding="utf-8"))
        for i, chunk in enumerate(split_into_chunks(page["text"])):
            if len(chunk) < MIN_CHARS or chunk in seen:
                continue
            seen.add(chunk)
            all_chunks.append({
                "chunk_id": f"{path.stem}-{i}",
                "text": chunk,
                "url": page["url"],
                "title": page["title"],
                "fetched_at": page["fetched_at"],
            })

    OUT_FILE.write_text(json.dumps(all_chunks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(all_chunks)} chunks to {OUT_FILE}")


if __name__ == "__main__":
    main()