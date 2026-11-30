import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from pathlib import Path

fig, ax = plt.subplots(figsize=(11, 6.5)); ax.set_xlim(0, 11); ax.set_ylim(0, 6.5); ax.axis("off")
def box(x, y, w, text):
    ax.add_patch(FancyBboxPatch((x, y), w, 0.9, boxstyle="round,pad=0.05", fc="#eef3fb", ec="#345"))
    ax.text(x + w / 2, y + 0.45, text, ha="center", va="center", fontsize=10)
def arrow(a, b, label="", at=None):
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="->", color="#345"))
    if label: ax.text(*at, label, fontsize=9, ha="center")
box(0.2, 5, 2.2, "CLI\nuser message")
box(3.9, 5, 3.2, "LLM node\niteration + 1, choose action")
box(8.6, 5, 2.2, "END\nanswer or question")
box(3.9, 2.8, 3.2, "Tool node\nrun, catch errors, log")
box(0.5, 0.6, 2.8, "predict_churn\nscikit-learn model")
box(4.1, 0.6, 2.8, "search_policies\nChromaDB")
box(7.7, 0.6, 2.8, "find_offers\nNeo4j")
arrow((2.45, 5.45), (3.85, 5.45))
arrow((7.15, 5.45), (8.55, 5.45), "no tool call\nor limit", (7.85, 5.6))
arrow((4.8, 4.95), (4.8, 3.75), "tool call\n(iteration < 5)", (3.9, 4.2))
arrow((6.2, 3.75), (6.2, 4.95), "JSON result", (7.0, 4.3))
for x in (1.9, 5.5, 9.1): arrow((5.5, 2.75), (x, 1.55))
ax.text(5.5, 6.25, "State: messages, tool_results, iteration (max 5)", ha="center", fontsize=11)
plt.savefig(Path(__file__).parent / "architecture.png", dpi=150, bbox_inches="tight")
