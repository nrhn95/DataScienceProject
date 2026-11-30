# Customer Churn Retention Agent (Project 6)
An LLM-powered customer retention assistant built with **LangGraph**, combining a **scikit-learn** churn classifier, **ChromaDB** policy RAG, and a **Neo4j** offer eligibility knowledge graph.

> **Educational Project:** All offers, customer segments, and retention policies are simulated for academic purposes. Churn scores are model estimates, not certainties.

![Architecture](docs/architecture.png)

## 1. System Architecture
The agent uses a `StateGraph` (`src/agent.py`) with two nodes and a conditional router:
- **`agent` (LLM node):** Analyzes the conversation, increments `iteration` (max `5`), and chooses to call one or more tools, ask the user for missing information, or return a final grounded response. On the 5th iteration, tools are unbound and accumulated `tool_results` are passed as JSON to produce a final summary of findings and unresolved items.
- **`tools` (Tool node):** Executes requested tool calls (`predict_churn`, `search_policies`, `find_offers`), catches validation/runtime errors without crashing, logs each call, and returns structured JSON via `ToolMessage`.

## 2. Technology Stack
- **Orchestration:** LangGraph, LangChain Core
- **LLM:** Configurable via `LLM_MODEL` (`langchain-google-genai`, `langchain-groq`, or `langchain-ollama`)
- **ML Classification:** `scikit-learn` (`LogisticRegression`), `pandas`, `joblib`
- **Vector RAG:** `chromadb` (persistent local client with `all-MiniLM-L6-v2` embeddings)
- **Graph Knowledge Base:** `neo4j` Python driver
- **Interfaces:** CLI (`src/main.py`), Streamlit Web Chat (`src/app.py`), ChromaDB Viewer (`src/view_db.py`)

## 3. Dataset Description
- **File:** `data/telco.csv` (Telco Customer Churn dataset, 7,043 customer records).
- **Target:** `Churn` (`Yes` / `No`).
- **Features:** 19 customer attributes including numeric fields (`SeniorCitizen`, `tenure`, `MonthlyCharges`, `TotalCharges`) and categorical fields (`Contract`, `InternetService`, `TechSupport`, `PaymentMethod`, add-ons, demographics). `TotalCharges` blanks (11 rows with `tenure = 0`) are coerced to `0`.

## 4. Environment Setup (Python 3.11 or 3.12)
1. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate      # Windows
   # source .venv/bin/activate # macOS/Linux
   ```
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in your LLM API key, `LLM_MODEL`, and Neo4j credentials (`NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`).

## 5. ML Training, RAG Ingestion & Neo4j Seeding
Run from the project root:

- **Train ML Model** (saves `models/churn.joblib`; balanced `LogisticRegression`, ROC-AUC `0.84`, recall `0.78`, precision `0.50`, accuracy `0.74` on a 20% stratified split):
  ```powershell
  python src/train.py
  ```
- **Ingest RAG Documents into ChromaDB** (backs up `chroma_db/`, chunks `data/docs/*.md` with size `600` and overlap `100`, skips unchanged files, removes orphaned chunks, and verifies retrieval):
  ```powershell
  python src/ingest_documents.py
  ```
  *ChromaDB Persistence:* Embeddings and metadata are stored locally in `chroma_db/` (`chroma.sqlite3` + HNSW index) in the `"policies"` collection using cosine similarity. Inspect stored chunks anytime with `streamlit run src/view_db.py`.
- **Seed Neo4j Knowledge Graph** (creates uniqueness constraints and `Offer`, `Segment`, `Plan`, and `Requirement` nodes/relationships in your configured Neo4j database):
  ```powershell
  python src/graph_tool.py
  ```

## 6. Running the Agent
- **CLI Chat:**
  ```powershell
  python src/main.py
  ```
- **Streamlit Web Chat:**
  ```powershell
  streamlit run src/app.py
  ```

## 7. Tools & Example User Queries
| Tool | Input | Output |
|---|---|---|
| `predict_churn` | `customer_id` and/or `features` | `churn_score`, `will_churn`, `risk` (`low`/`medium`/`high`), `profile` |
| `search_policies` | `query` | Top 3 passages with `source` filename and `distance` |
| `find_offers` | `customer_id` or `features` | `eligible` and `not_eligible` offers (with `failed` conditions) |

**Example Queries:**
- *ML-only:* `"Will customer 7590-VHVEG leave?"` or `"What if customer 7590-VHVEG signs a two year contract?"`
- *RAG-only:* `"What does the AutoPay credit require?"` or `"What should support do when a customer complains about repeated outages?"`
- *Neo4j-only:* `"Which offers can customer 7590-VHVEG get?"` or `"Why is customer 7590-VHVEG not eligible for the Annual Switch Discount?"`
- *Multi-tool:* `"Assess customer 7590-VHVEG and draft a retention message."`

## 8. Testing
- **Offline Tests** (no LLM key or Neo4j server required):
  ```powershell
  python tests/test_offline.py
  ```
- **Standalone Tool Check** (runs each tool independently):
  ```powershell
  python src/check_tools.py
  ```
- **End-to-End LLM Scenarios** (runs 16 scenarios and writes `docs/test_logs.md`):
  ```powershell
  python src/run_scenarios.py
  ```
- **Agent Logs:** Recorded per iteration in `logs/agent.log`.

## 9. Known Limitations
- Conversation memory (`InMemorySaver`) is ephemeral and resets when the CLI or Streamlit session restarts.
- `churn_score` is an uncalibrated score from a class-balanced model, not a calibrated probability.
- All offers, segments, and policies are simulated for educational purposes.
- Full end-to-end execution requires an active LLM API key and a running Neo4j instance.
