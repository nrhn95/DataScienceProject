"""Browse the ChromaDB data. Run from the project root: streamlit run src/view_db.py"""
import streamlit as st
from rag import vectorstore

st.set_page_config(page_title="ChromaDB viewer", layout="wide")
st.title("ChromaDB (LangChain Chroma store): policies collection")
data = vectorstore.get(include=["documents", "metadatas", "embeddings"])
st.write(f"Chunks stored: {len(data['ids'])}")
st.dataframe([{"id": i, "source": m["source"], "chunk": m["chunk"], "text": d,
               "vector size": len(e), "first values": str([round(float(x), 3) for x in e[:5]])}
              for i, d, m, e in zip(data["ids"], data["documents"], data["metadatas"], data["embeddings"])],
             width="stretch")
for i, d in zip(data["ids"], data["documents"]):
    with st.expander(i):
        st.text(d)
