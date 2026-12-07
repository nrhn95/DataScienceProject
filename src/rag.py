"""RAG over the policy documents, built with LangChain components on top of ChromaDB.

  Document loading   langchain_core.documents.Document     (one Document per .md file)
  Chunking           RecursiveCharacterTextSplitter        (600 characters, 100 overlap)
  Embeddings         langchain_core.embeddings.Embeddings  (all-MiniLM-L6-v2 through ChromaDB's ONNX runtime, no PyTorch)
  Vector store       langchain_chroma.Chroma               (persistent, cosine distance, folder chroma_db/)
  Retrieval          similarity_search_with_score / as_retriever

Build the index with:  python src/ingest_documents.py
"""
from pathlib import Path
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

DOCS_DIR = Path("data/docs")
CHUNK_SIZE, CHUNK_OVERLAP = 600, 100


class MiniLMEmbeddings(Embeddings):
    """LangChain Embeddings interface around the all-MiniLM-L6-v2 model that ships with ChromaDB.
    (The model file, about 80 MB, is downloaded the first time text is embedded.)"""
    def __init__(self):
        self._fn = DefaultEmbeddingFunction()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[float(x) for x in v] for v in self._fn(texts)]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)

vectorstore = Chroma(collection_name="policies", embedding_function=MiniLMEmbeddings(),
                     persist_directory="chroma_db", collection_metadata={"hnsw:space": "cosine"})


def load_documents() -> list[Document]:
    """One LangChain Document per policy file; the file name is kept as metadata."""
    return [Document(page_content=p.read_text(encoding="utf-8"), metadata={"source": p.name})
            for p in sorted(DOCS_DIR.glob("*.md"))]


def chunk(document: Document) -> list[Document]:
    """Split one document into chunks with ids like 'offer_autopay-0' and metadata source/chunk."""
    parts = splitter.split_documents([document])
    stem = Path(document.metadata["source"]).stem
    for i, part in enumerate(parts):
        part.id = f"{stem}-{i}"
        part.metadata["chunk"] = i
    return parts


def ingest():
    """Simple full indexing: load, split, embed and store every document (existing ids are overwritten)."""
    for document in load_documents():
        parts = chunk(document)
        vectorstore.add_documents(parts, ids=[p.id for p in parts])
    print("chunks stored:", len(vectorstore.get()["ids"]))


def search_policies(query: str, k: int = 3) -> dict:
    if not query or not query.strip():
        return {"ok": False, "error": "Query is empty"}
    results = vectorstore.similarity_search_with_score(query, k=min(max(int(k), 1), 5))
    hits = [{"text": d.page_content, "source": d.metadata["source"], "distance": round(float(s), 3)}
            for d, s in results]
    if not hits:
        return {"ok": False, "error": "No documents indexed. Run: python src/ingest_documents.py"}
    return {"ok": True, "passages": hits}


# A LangChain retriever (Runnable) over the same store, for use in chains if ever needed
retriever = vectorstore.as_retriever(search_kwargs={"k": 3})

if __name__ == "__main__":
    ingest()
