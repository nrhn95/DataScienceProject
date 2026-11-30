# Phase 1 Audit Report — Customer Churn Retention Agent

## 1. Existing Architecture
The project implements an LLM-powered customer churn retention assistant using **LangGraph** (`StateGraph`), **scikit-learn**, **ChromaDB**, and **Neo4j**:
- **ML Classification (`src/train.py`, `src/ml_tool.py`, `models/churn.joblib`):** A `LogisticRegression(max_iter=2000, class_weight="balanced")` pipeline trained on `data/telco.csv` (7,043 rows, 19 features). `predict_churn()` validates `customer_id` lookups, feature overrides (what-if scenarios), categorical values, and numeric bounds.
- **Vector RAG (`src/rag.py`, `chroma_db/`, `data/docs/*.md`):** Persistent ChromaDB (`chroma_db/`, collection `"policies"`, cosine space) storing chunked markdown documents (`size=600`, `overlap=100`). `search_policies()` returns top-k (`k=3`) passages with `source` and `distance`.
- **Neo4j Graph (`src/graph_tool.py`):** Models `Offer`, `Segment`, `Plan`, and `Requirement` nodes with `TARGETS`, `APPLIES_TO`, `CAN_USE`, and `REQUIRES` relationships for 6 offers (`OFF1`–`OFF6`). `seed()` creates constraints and merges the graph; `find_offers()` queries Neo4j and evaluates eligibility rules.
- **LangGraph Agent (`src/agent.py`, `src/tools.py`):** `StateGraph(AgentState)` with `agent` (LLM) node, `tools` (Tool) node, conditional edge `route`, and `InMemorySaver` checkpointer. `MAX_ITERATIONS = 5`.
- **Interfaces (`src/main.py`, `src/app.py`, `src/view_db.py`):** CLI (`main.py`), Streamlit web chat (`app.py`), and ChromaDB viewer (`view_db.py`).
- **Testing & Logs (`src/check_tools.py`, `tests/test_offline.py`, `src/run_scenarios.py`, `docs/test_logs.md`, `logs/agent.log`):** Standalone tool checks, offline mocked unit tests, and 11 recorded end-to-end LLM scenarios.

---

## 2. Working Components
- **ML pipeline and validation:** `predict_churn` handles valid IDs, what-if overrides, unknown IDs, missing features, invalid categoricals, and negative numbers cleanly.
- **ChromaDB persistence:** `chroma_db/chroma.sqlite3` and HNSW index files exist and are persisted on disk.
- **Neo4j schema & eligibility evaluation:** `graph_tool.py` cleanly separates graph querying (`QUERY`) from requirement evaluation (`meets()`), returning both `eligible` and `not_eligible` (with `failed` reasons).
- **LangGraph state & error handling:** `AgentState` tracks `messages`, `iteration`, and `tool_results`. Tool exceptions and LLM exceptions are caught without crashing. Iteration 5 unbinds tools and passes `tool_results` as JSON to force a grounded final summary.
- **Logging:** `logs/agent.log` records user prompts, iteration numbers, actions, tool inputs, tool outputs, and final responses.
- **Streamlit & CLI:** Both interfaces invoke the same `create_app()` graph and display/log results cleanly.

---

## 3. Missing Components & Gaps
1. **RAG Knowledge Base Coverage (`data/docs/`):**
   - Currently 10 short markdown files (9–14 lines each).
   - Gaps exist in: **Customer Segmentation** (no dedicated explanation of segments), **Churn Prevention Strategies** (only 1 sentence in `retention_policy.md`), **Customer Complaints & Escalation** (minimal detail), and **Discount Policies** (no unified rules on stacking, duration, and early termination).
2. **Standalone Reproducible Ingestion Script:**
   - Ingestion currently lives only inside `src/rag.py` (`ingest()`), which uses `upsert()` without backing up `chroma_db/`, without cleaning up orphaned chunks if documents shrink/change, and without post-ingestion verification. A standalone `src/ingest_documents.py` is missing.
3. **Scenario Coverage (`src/run_scenarios.py`, `docs/test_logs.md`):**
   - Currently 11 scenarios. Missing explicit coverage for:
     - **Retrieval Failure** (querying a policy topic not present in `data/docs/`).
     - **Neo4j-Only Ineligibility Explanation** (asking why a customer is *not* eligible for a specific offer).
     - **RAG-Only Complaint / Strategy Queries**.
     - **Complex Multi-Tool Strategy Comparison** (customer considering cancellation).
4. **Documentation (`README.md`):**
   - Line 41 incorrectly states `"Command-line only"` despite `src/app.py` (Streamlit UI) existing.
   - Missing detailed sections for dataset description, ChromaDB persistence details, Streamlit execution, example queries, and known limitations.
5. **Local Virtual Environment:**
   - `.venv/` is not present in the workspace directory (ignored by `.gitignore`), so `tests/test_offline.py` cannot run in the global Python interpreter without setting up `.venv`.

---

## 4. Potential Bugs & Behavioral Issues
1. **Artificial Single-Tool-Per-Iteration Limit (`src/agent.py` lines 14, 94–96):**
   - `SYSTEM` instructs `"- One tool call per turn."` and `tool_node` rejects any 2nd+ tool call in the same iteration (`"Not executed: one tool per iteration."`).
   - If the LLM requests multiple tools in one round (e.g., `predict_churn` and `find_offers` for the same customer), blocking the second call wastes an iteration and can cause unnecessary iteration-limit cutoffs.
2. **Orphaned Chunks on Re-ingestion (`src/rag.py` lines 11–15):**
   - `col.upsert(ids=[f"{path.stem}-{i}" ...])` does not remove old chunks if a document is shortened or deleted.
3. **README Accuracy:**
   - `README.md` claims `"Command-line only"`, contradicting `src/app.py`.

---

## 5. Data and Database Dependencies
- **Dataset:** `data/telco.csv` (Telco Customer Churn dataset).
- **ML Artifact:** `models/churn.joblib` (depends on `scikit-learn`, `pandas`, `joblib`).
- **Vector DB:** `chroma_db/` (depends on `chromadb` and its default `all-MiniLM-L6-v2` ONNX embedding model).
- **Graph DB:** External Neo4j instance (configured via `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD` in `.env`; not present in the workspace by default).
- **LLM Provider:** Configured via `LLM_MODEL` and provider API key in `.env`.

---

## 6. Recommended Improvements
1. **LangGraph Loop (`src/agent.py`):** Allow `tool_node` to execute all tool calls requested by the LLM in a single iteration while keeping `MAX_ITERATIONS = 5` on LLM rounds and preserving `one-tool` compatibility in `tests/test_offline.py`.
2. **Grounding (`src/agent.py`):** Strengthen `SYSTEM` prompt to explicitly require explaining offer eligibility/ineligibility from actual `find_offers` output, citing RAG sources, and never claiming an unexecuted tool was run.
3. **RAG Documents (`data/docs/`):** Add 4 focused, realistic, clearly simulated policy documents covering Customer Segmentation, Churn Prevention Strategies, Customer Complaints & Escalation, and Discount Policies (bringing total from 10 to 14 documents).
4. **RAG Ingestion (`src/ingest_documents.py`):** Create a reproducible ingestion script that backs up `chroma_db/`, performs controlled ingestion without duplicates/orphans, and verifies chunk count and retrieval.
5. **Scenarios (`src/run_scenarios.py`):** Expand from 11 to 16 scenarios covering all required categories (ML-only, RAG-only, Neo4j-only, Combined, Missing info, Invalid input, Retrieval failure, Complex multi-tool).
6. **Documentation (`README.md`):** Update to include all 14 required sections and fix the `"Command-line only"` inaccuracy.

---

## 7. Files Requiring Modifications / Additions
- **Modify:** `src/agent.py`, `src/run_scenarios.py`, `README.md`, `tests/test_offline.py` (additions only, preserving existing assertions).
- **Create:** `data/docs/customer_segments.md`, `data/docs/churn_prevention_strategies.md`, `data/docs/complaints_and_escalation.md`, `data/docs/discount_policy.md`, `src/ingest_documents.py`, `FINAL_AUDIT_REPORT.md`.
- **Leave Unchanged:** `src/train.py`, `src/ml_tool.py`, `src/graph_tool.py`, `src/tools.py`, `src/main.py`, `src/app.py`, `src/view_db.py`, `src/check_tools.py`, `models/churn.joblib`, `data/telco.csv`, `docs/architecture.png`.
