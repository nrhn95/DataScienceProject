"""Independent tool test (no LLM, no agent). Needs Neo4j running and seeded for the Neo4j checks.
Run from the project root:  python src/check_tools.py
Prints PASS/FAIL per check and exits with code 1 if anything failed."""
import json, os, sys
from pathlib import Path
from dotenv import load_dotenv
os.chdir(Path(__file__).resolve().parent.parent)
load_dotenv(".env")
from tools import predict_churn, search_policies, find_offers

CHECKS = [  # name, tool, input, test on the result, what a pass means
    ("ML: known customer", predict_churn, {"customer_id": "7590-VHVEG"},
     lambda r: r["ok"] and 0 <= r["churn_score"] <= 1 and r["risk"] in ("low", "medium", "high"), "score and risk returned"),
    ("ML: what-if override", predict_churn, {"customer_id": "7590-VHVEG", "features": {"Contract": "Two year"}},
     lambda r: r["ok"] and r["profile"]["Contract"] == "Two year", "override applied"),
    ("ML: unknown customer", predict_churn, {"customer_id": "wrong-id"},
     lambda r: not r["ok"], "structured error, no crash"),
    ("ML: negative value", predict_churn, {"customer_id": "7590-VHVEG", "features": {"tenure": -5}},
     lambda r: not r["ok"], "invalid input rejected"),
    ("ML: missing features", predict_churn, {"features": {"tenure": 3}},
     lambda r: not r["ok"] and r.get("missing"), "lists missing fields"),
    ("ChromaDB: semantic query", search_policies, {"query": "credit for automatic payment"},
     lambda r: r["ok"] and r["passages"][0]["source"] == "offer_autopay.md", "autopay document ranked first"),
    ("ChromaDB: empty query", search_policies, {"query": " "},
     lambda r: not r["ok"], "empty query rejected"),
    ("Neo4j: eligibility", find_offers, {"customer_id": "7590-VHVEG"},
     lambda r: r["ok"] and {o["offer_id"] for o in r["eligible"]} == {"OFF2", "OFF3", "OFF6"}, "OFF2, OFF3, OFF6 eligible"),
    ("Neo4j: explore by reason", find_offers, {"reason": "technical"},
     lambda r: r["ok"] and r["offers"][0]["offer_id"] == "OFF2", "tech support offer found via relationships"),
    ("Neo4j: explore by segment", find_offers, {"segment": "senior"},
     lambda r: r["ok"] and r["offers"][0]["offer_id"] == "OFF4", "senior offer found"),
    ("Neo4j: no match", find_offers, {"offer_name": "zzz-unknown"},
     lambda r: not r["ok"], "structured error"),
    ("Neo4j: missing input", find_offers, {},
     lambda r: not r["ok"] and r.get("missing"), "asks for missing information"),
]

failed = 0
for name, tool, args, test, meaning in CHECKS:
    try:
        out = tool.invoke(args)
        ok = bool(test(out))
        detail = meaning if ok else json.dumps(out)[:300]
    except Exception as e:
        ok, detail = False, f"{type(e).__name__}: {str(e)[:200]}"
        if name.startswith("Neo4j"):
            detail += "  -> is Neo4j running, .env filled and `python src/graph_tool.py` run?"
    failed += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {name:28s} {detail}")
print(f"\n{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
sys.exit(1 if failed else 0)
