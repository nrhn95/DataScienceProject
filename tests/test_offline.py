"""Checks that need no LLM key, Neo4j server or model download. Run: python tests/test_offline.py"""
import hashlib, logging, os, sys, tempfile
logging.disable(logging.CRITICAL)   # one test raises on purpose
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT); sys.path.insert(0, str(ROOT / "src"))

from langchain_core.messages import AIMessage
import graph_tool, rag
from agent import build_agent
from tools import predict_churn, find_offers, search_policies, TOOLS

# ML tool
r = predict_churn.invoke({"customer_id": "7590-VHVEG"})
assert r["ok"] and r["risk"] == "high"
assert not predict_churn.invoke({"customer_id": "nope"})["ok"]
assert predict_churn.invoke({"features": {"tenure": 3}})["missing"]
assert not predict_churn.invoke({"customer_id": "7590-VHVEG", "features": {"tenure": -5}})["ok"]

# eligibility logic, with the database replaced by the seed data (filters mimic the Cypher WHERE clause)
def fake_records(offer=None, segment=None, reason=None, **_):
    rows = []
    for o in graph_tool.OFFERS:
        if offer and not (offer.lower() in o[1].lower() or o[0] == offer.upper()): continue
        if segment and segment.lower() not in o[2].lower(): continue
        if reason and reason.lower() not in o[5].lower(): continue
        rows.append({"id": o[0], "name": o[1], "segment": o[2], "plans": o[3], "reasons": [o[5]],
                     "requirements": [dict(zip(("field", "op", "value"), q)) for q in o[4]]})
    return rows
class Driver:
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def execute_query(self, query, **params):
        return type("Result", (), {"records": fake_records(**params)})
graph_tool.get_driver = Driver
r = find_offers.invoke({"customer_id": "7590-VHVEG"})
assert [o["offer_id"] for o in r["eligible"]] == ["OFF2", "OFF3", "OFF6"]
assert r["not_eligible"][0]["failed"] and r["eligible"][0]["addresses"]
assert find_offers.invoke({})["missing"]
assert not find_offers.invoke({"customer_id": "nope"})["ok"]

# Neo4j exploration (no customer): by reason, by segment, by offer name, no match, blank input
r = find_offers.invoke({"reason": "technical"})
assert r["ok"] and [o["offer_id"] for o in r["offers"]] == ["OFF2"] and r["offers"][0]["requirements"] == ["TechSupport eq No"]
assert [o["offer_id"] for o in find_offers.invoke({"segment": "senior"})["offers"]] == ["OFF4"]
assert [o["offer_id"] for o in find_offers.invoke({"offer_name": "autopay"})["offers"]] == ["OFF3"]
assert [o["offer_id"] for o in find_offers.invoke({"reason": "price"})["offers"]] == ["OFF1", "OFF3"]
assert not find_offers.invoke({"offer_name": "zzz-unknown"})["ok"]
assert not find_offers.invoke({"offer_name": "  "})["ok"]
# customer + filter: eligibility checked only for the matching offer
r = find_offers.invoke({"customer_id": "7590-VHVEG", "offer_name": "Loyalty"})
assert r["eligible"] == [] and [o["offer_id"] for o in r["not_eligible"]] == ["OFF5"]

# the exported Cypher script matches the seed data
import tempfile
cy = Path(tempfile.mkdtemp()) / "setup.cypher"
graph_tool.export_cypher(str(cy)); text = cy.read_text(encoding="utf-8")
assert text.count("MERGE (o:Offer") == len(graph_tool.OFFERS) and "CREATE CONSTRAINT" in text
assert all(f'"{o[1]}"' in text for o in graph_tool.OFFERS)
assert Path("neo4j/setup.cypher").read_text(encoding="utf-8") == text, "neo4j/setup.cypher is stale: python src/graph_tool.py --export"

# retrieval code path (LangChain splitter + Chroma vector store), with a stand-in embedding
# (does NOT test search quality: that needs the real model, see src/check_tools.py)
from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings
class Hash(Embeddings):
    def embed_documents(self, texts):
        return [[b / 255 for b in hashlib.sha256(t.encode()).digest()] for t in texts]
    def embed_query(self, text): return self.embed_documents([text])[0]
rag.vectorstore = Chroma(collection_name="test_docs", embedding_function=Hash(),
                         persist_directory=tempfile.mkdtemp(), collection_metadata={"hnsw:space": "cosine"})
docs = rag.load_documents()
assert docs and all(d.metadata["source"].endswith(".md") for d in docs)
parts = rag.chunk(docs[0])
assert parts and parts[0].id == f"{Path(docs[0].metadata['source']).stem}-0" and parts[0].metadata["chunk"] == 0
assert all(len(p.page_content) <= rag.CHUNK_SIZE for p in parts)
rag.ingest()
r = search_policies.invoke({"query": "autopay"})
assert r["ok"] and len(r["passages"]) == 3 and r["passages"][0]["source"].endswith(".md")
assert not search_policies.invoke({"query": " "})["ok"]
# incremental sync script: first run indexes everything, second run skips unchanged files
import ingest_documents
first = ingest_documents.sync_documents(); second = ingest_documents.sync_documents()
assert first["updated"] == first["files_total"] and second["skipped"] == second["files_total"] and second["updated"] == 0
assert second["chunks_total"] == first["chunks_total"]

# agent loop with scripted models
class Fake:
    def __init__(self, script, bound=False): self.script, self.bound = script, bound
    def bind_tools(self, tools, tool_choice=None): return Fake(self.script, tool_choice != "none")
    def invoke(self, messages): return self.script(messages, self.bound)

def call(name, args, n):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": f"c{n}", "type": "tool_call"}])

def run(script, thread="t", app=None):
    app = app or build_agent(Fake(script), TOOLS)
    return app, app.invoke({"messages": [("user", "x")], "iteration": 0, "tool_results": []},
                           {"configurable": {"thread_id": thread}})

def forever(m, bound):
    return call("predict_churn", {"customer_id": "7590-VHVEG"}, len(m)) if bound else AIMessage("limit was reached")
app, s = run(forever)
assert s["iteration"] == 5 and len(s["tool_results"]) == 4 and s["messages"][-1].text == "limit was reached"
_, s = run(forever, app=app)                      # counter resets on the next request
assert s["iteration"] == 5

_, s = run(lambda m, b: AIMessage("hello there friend"))       # stops early
assert s["iteration"] == 1 and not s["tool_results"]

for name, args in [("no_such_tool", {}), ("predict_churn", {"features": {"Contract": "weekly"}})]:
    _, s = run(lambda m, b: AIMessage("sorry that failed") if m[-1].type == "tool" else call(name, args, 1))
    assert s["tool_results"][0]["result"]["ok"] is False

def broken(m, b): raise ConnectionError("down")
_, s = run(broken)
assert "unavailable" in s["messages"][-1].text
# model ignores the limit, or answers with one word: readable summary, no raw JSON
for script in (lambda m, b: call("predict_churn", {"customer_id": "7590-VHVEG"}, len(m)),
               lambda m, b: AIMessage("data")):
    _, s = run(script)
    text = s["messages"][-1].text
    assert "unresolved" in text and "{" not in text and not s["messages"][-1].tool_calls
# the last call gets the results as plain text, with no tool messages
seen = []
def spy(m, bound):
    if bound: return call("predict_churn", {"customer_id": "7590-VHVEG"}, len(m))
    seen.extend(m); return AIMessage("here is the final report")
_, s = run(spy)
assert [x.type for x in seen] == ["system", "human"] and "churn_score" in seen[1].content
assert s["messages"][-1].text == "here is the final report"

# multiple tool calls in a single iteration
def multi(m, bound):
    if m[-1].type == "tool":
        return AIMessage("combined both results cleanly")
    return AIMessage("", tool_calls=[
        {"name": "predict_churn", "args": {"customer_id": "7590-VHVEG"}, "id": "m1", "type": "tool_call"},
        {"name": "find_offers", "args": {"customer_id": "7590-VHVEG"}, "id": "m2", "type": "tool_call"},
    ])
_, s = run(multi)
assert s["iteration"] == 2 and len(s["tool_results"]) == 2
assert all(r["result"]["ok"] for r in s["tool_results"])

print("ALL OFFLINE TESTS PASSED")