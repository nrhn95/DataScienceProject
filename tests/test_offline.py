"""Checks that need no LLM key, Neo4j server or model download. Run: python tests/test_offline.py"""
import hashlib, logging, os, sys, tempfile
logging.disable(logging.CRITICAL)   # one test raises on purpose
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT); sys.path.insert(0, str(ROOT / "src"))

import chromadb
from chromadb import EmbeddingFunction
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

# eligibility logic, with the database replaced by the seed data
class Result:
    records = [{"id": o[0], "name": o[1], "segment": o[2], "plans": o[3],
                "requirements": [dict(zip(("field", "op", "value"), q)) for q in o[4]]}
               for o in graph_tool.OFFERS]
class Driver:
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def execute_query(self, *a, **k): return Result
graph_tool.get_driver = Driver
r = find_offers.invoke({"customer_id": "7590-VHVEG"})
assert [o["offer_id"] for o in r["eligible"]] == ["OFF2", "OFF3", "OFF6"]
assert find_offers.invoke({})["missing"]

# retrieval code path, with a stand-in embedding (does NOT test search quality)
class Hash(EmbeddingFunction):
    def __init__(self): pass
    def __call__(self, texts):
        return [[b / 255 for b in hashlib.sha256(t.encode()).digest()] for t in texts]
rag.col = chromadb.PersistentClient(path=tempfile.mkdtemp()).get_or_create_collection(
    "test_docs", embedding_function=Hash())
rag.ingest()
r = search_policies.invoke({"query": "autopay"})
assert r["ok"] and len(r["passages"]) == 3 and r["passages"][0]["source"].endswith(".md")
assert not search_policies.invoke({"query": " "})["ok"]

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