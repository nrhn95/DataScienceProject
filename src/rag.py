import sys
from pathlib import Path
import chromadb

client = chromadb.PersistentClient(path="chroma_db")
col = client.get_or_create_collection("policies", metadata={"hnsw:space": "cosine"})

def chunk(text, size=600, overlap=100):
    return [text[i:i + size] for i in range(0, max(len(text) - overlap, 1), size - overlap)]

def ingest():
    for path in Path("data/docs").glob("*.md"):
        parts = chunk(path.read_text(encoding="utf-8"))
        col.upsert(ids=[f"{path.stem}-{i}" for i in range(len(parts))], documents=parts,
                   metadatas=[{"source": path.name, "chunk": i} for i in range(len(parts))])
    print("chunks stored:", col.count())

def search_policies(query: str, k: int = 3) -> dict:
    if not query or not query.strip():
        return {"ok": False, "error": "Query is empty"}
    r = col.query(query_texts=[query], n_results=min(max(int(k), 1), 5))
    hits = [{"text": d, "source": m["source"], "distance": round(s, 3)}
            for d, m, s in zip(r["documents"][0], r["metadatas"][0], r["distances"][0])]
    if not hits:
        return {"ok": False, "error": "No documents indexed. Run: python src/rag.py"}
    return {"ok": True, "passages": hits}

if __name__ == "__main__":
    ingest()
