"""Phase 1 check: each tool on its own, without the LLM."""
import json, os
from pathlib import Path
from dotenv import load_dotenv
os.chdir(Path(__file__).resolve().parent.parent)
load_dotenv(".env")
from tools import predict_churn, search_policies, find_offers

for name, tool, args in [
    ("ML", predict_churn, {"customer_id": "7590-VHVEG"}),
    ("ML invalid", predict_churn, {"customer_id": "wrong-id"}),
    ("ChromaDB", search_policies, {"query": "credit for automatic payment"}),
    ("ChromaDB invalid", search_policies, {"query": " "}),
    ("Neo4j", find_offers, {"customer_id": "7590-VHVEG"}),
    ("Neo4j invalid", find_offers, {}),
]:
    try:
        print(f"\n== {name}\n{json.dumps(tool.invoke(args), indent=1)}")
    except Exception as e:
        print(f"\n== {name}\nFAILED: {type(e).__name__}: {e}")
