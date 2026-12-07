"""Controlled, reproducible document ingestion for the LangChain + ChromaDB vector store.
Loads documents, splits them with RecursiveCharacterTextSplitter, embeds and stores the chunks.
Backs up existing chroma_db/ before updating, skips unchanged documents,
removes orphaned chunks, and verifies count and retrieval.

Run from project root:
    python src/ingest_documents.py
"""
import hashlib
import shutil
from datetime import datetime
from pathlib import Path
import rag

DB_DIR = Path("chroma_db")
BACKUP_ROOT = Path("backups")


def backup_db() -> Path | None:
    if not DB_DIR.exists():
        return None
    BACKUP_ROOT.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = BACKUP_ROOT / f"chroma_db_{stamp}"
    shutil.copytree(DB_DIR, dest)
    return dest


def file_hash(text: str) -> str:
    # the chunking settings are part of the hash, so changing them re-indexes every document
    key = f"{text}|{rag.CHUNK_SIZE}|{rag.CHUNK_OVERLAP}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def sync_documents() -> dict:
    documents = rag.load_documents()
    existing = rag.vectorstore.get(include=["metadatas"])
    existing_by_source: dict[str, list[tuple[str, str]]] = {}
    for doc_id, meta in zip(existing["ids"], existing["metadatas"]):
        src = meta.get("source", "")
        existing_by_source.setdefault(src, []).append((doc_id, meta.get("doc_hash", "")))

    active_sources = {d.metadata["source"] for d in documents}
    removed_ids = [
        doc_id
        for src, items in existing_by_source.items()
        if src not in active_sources
        for doc_id, _ in items
    ]
    if removed_ids:
        rag.vectorstore.delete(ids=removed_ids)

    added_or_updated = 0
    skipped = 0
    for document in documents:
        source = document.metadata["source"]
        h = file_hash(document.page_content)
        parts = rag.chunk(document)
        expected_ids = [p.id for p in parts]

        prev = existing_by_source.get(source, [])
        prev_ids = [doc_id for doc_id, _ in prev]
        prev_hashes = {doc_hash for _, doc_hash in prev}
        if sorted(prev_ids) == sorted(expected_ids) and prev_hashes == {h}:
            skipped += 1
            continue

        if prev_ids:
            rag.vectorstore.delete(ids=prev_ids)
        for part in parts:
            part.metadata["doc_hash"] = h
        rag.vectorstore.add_documents(parts, ids=expected_ids)
        added_or_updated += 1

    return {
        "files_total": len(documents),
        "updated": added_or_updated,
        "skipped": skipped,
        "removed_orphans": len(removed_ids),
        "chunks_total": len(rag.vectorstore.get()["ids"]),
    }


def verify_retrieval() -> None:
    for q in ["AutoPay credit requirements", "customer complaint escalation", "churn risk high"]:
        res = rag.search_policies(q, k=3)
        assert res["ok"] and res["passages"], f"Verification failed for query: {q}"
        sources = [p["source"] for p in res["passages"]]
        print(f"Verify '{q}' -> {sources}")


if __name__ == "__main__":
    backup = backup_db()
    if backup:
        print(f"Backed up existing DB to: {backup}")
    stats = sync_documents()
    print("Ingestion summary:", stats)
    verify_retrieval()
