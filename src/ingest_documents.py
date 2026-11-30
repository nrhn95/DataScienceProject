"""Controlled, reproducible document ingestion for ChromaDB.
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

DOCS_DIR = Path("data/docs")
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
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def sync_documents() -> dict:
    paths = sorted(DOCS_DIR.glob("*.md"))
    existing = rag.col.get(include=["metadatas"])
    existing_by_source: dict[str, list[tuple[str, str]]] = {}
    for doc_id, meta in zip(existing["ids"], existing["metadatas"]):
        src = meta.get("source", "")
        existing_by_source.setdefault(src, []).append((doc_id, meta.get("doc_hash", "")))

    active_sources = {p.name for p in paths}
    removed_ids = [
        doc_id
        for src, items in existing_by_source.items()
        if src not in active_sources
        for doc_id, _ in items
    ]
    if removed_ids:
        rag.col.delete(ids=removed_ids)

    added_or_updated = 0
    skipped = 0
    for path in paths:
        text = path.read_text(encoding="utf-8")
        h = file_hash(text)
        parts = rag.chunk(text)
        expected_ids = [f"{path.stem}-{i}" for i in range(len(parts))]

        prev = existing_by_source.get(path.name, [])
        prev_ids = [doc_id for doc_id, _ in prev]
        prev_hashes = {doc_hash for _, doc_hash in prev}
        if prev_ids == expected_ids and prev_hashes == {h}:
            skipped += 1
            continue

        if prev_ids:
            rag.col.delete(ids=prev_ids)

        rag.col.upsert(
            ids=expected_ids,
            documents=parts,
            metadatas=[{"source": path.name, "chunk": i, "doc_hash": h} for i in range(len(parts))],
        )
        added_or_updated += 1

    return {
        "files_total": len(paths),
        "updated": added_or_updated,
        "skipped": skipped,
        "removed_orphans": len(removed_ids),
        "chunks_total": rag.col.count(),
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
