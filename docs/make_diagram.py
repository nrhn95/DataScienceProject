"""Redraws docs/architecture.png.  Run:  python docs/make_diagram.py   (needs matplotlib)"""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from pathlib import Path

fig, ax = plt.subplots(figsize=(13, 9)); ax.set_xlim(0, 13); ax.set_ylim(0, 9); ax.axis("off")
def box(x, y, w, h, text, fc="#eef3fb", ec="#345", fs=10):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05", fc=fc, ec=ec, lw=1.3))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs)
def arrow(a, b, label="", at=None, color="#345", style="->"):
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle=style, color=color, lw=1.3))
    if label: ax.text(*at, label, fontsize=9, ha="center", va="center",
                      bbox=dict(fc="white", ec="none", pad=1.5))

ax.text(6.5, 8.7, "LangGraph agent: Customer Churn Retention (Project 6)", ha="center", fontsize=13, weight="bold")
ax.text(6.5, 8.3, "State: messages, tool_results, iteration (max 5, reset on every user request)", ha="center", fontsize=10)

box(0.2, 6.6, 2.4, 1.0, "Interface\nCLI (main.py)\nStreamlit (app.py)", "#f6f0e4")
box(4.3, 6.4, 4.4, 1.4, "LLM node (agent_node)\niteration = iteration + 1\nanalyse request + previous results\nchoose an action", "#e9e4f7")
box(10.3, 6.9, 2.5, 1.0, "END\nfinal grounded answer", "#e3f4e6")
box(10.3, 5.5, 2.5, 1.0, "END\nask user for\nmissing information", "#e3f4e6")
box(10.3, 4.1, 2.5, 1.1, "END at iteration 5\ntools unbound: report\nfound + unresolved", "#fbe6e6")
box(4.3, 3.7, 4.4, 1.1, "Tool node (tool_node)\nrun tools, catch errors,\nlog input/output, add JSON to state", "#e9e4f7")

arrow((2.65, 7.1), (4.25, 7.1), "user\nmessage", (3.45, 7.5))
arrow((8.75, 7.4), (10.25, 7.4), "no tool call", (9.5, 7.7))
arrow((8.75, 6.9), (10.25, 6.1), "question", (9.5, 6.7))
arrow((8.75, 6.6), (10.25, 4.8), "iteration = 5", (9.5, 5.5), color="#a33")
arrow((5.6, 6.35), (5.6, 4.85), "tool call(s)\nand iteration < 5", (4.55, 5.6))
arrow((7.4, 4.85), (7.4, 6.35), "structured JSON\nresults", (8.35, 5.6))

box(0.4, 0.9, 3.6, 1.7, "predict_churn\nscikit-learn model\nmodels/churn.joblib\n(validates input, returns score + risk)", "#fdf0dd")
box(4.7, 0.9, 3.6, 1.7, "search_policies  (LangChain RAG)\nSplitter + Chroma vector store\n14 docs, 26 chunks  chroma_db/\n(returns passages + source)", "#e0f3f3")
box(9.0, 0.9, 3.6, 1.7, "find_offers\nNeo4j graph (neo4j/setup.cypher)\neligibility by customer, or\nexplore by offer / segment / reason", "#e3f4e6")
for x in (2.2, 6.5, 10.8):
    arrow((6.5, 3.65), (x, 2.65))
ax.text(6.5, 3.15, "tool errors return ok:false (no crash)", ha="center", fontsize=9, style="italic")

box(0.4, 3.7, 3.2, 1.1, "Logs\nlogs/agent.log\niteration, action,\ntool input, tool output", "#f2f2f2", fs=9)
arrow((4.25, 4.25), (3.65, 4.25), style="<-")
plt.savefig(Path(__file__).parent / "architecture.png", dpi=150, bbox_inches="tight")
