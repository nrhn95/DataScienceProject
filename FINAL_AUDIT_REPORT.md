# Final Audit Report — Customer Churn Retention Agent

## 1. Original Project Status
The repository contained a working LangGraph-based Customer Churn Retention Agent with:
- Trained ML classifier (`models/churn.joblib`) and `src/ml_tool.py`
- Persistent ChromaDB (`chroma_db/`) and `src/rag.py` with 10 markdown documents in `data/docs/`
- Neo4j seed & query tool (`src/graph_tool.py`)
- LangGraph `StateGraph` (`src/agent.py`, `src/tools.py`)
- CLI (`src/main.py`), Streamlit web chat (`src/app.py`), ChromaDB viewer (`src/view_db.py`)
- Offline test suite (`tests/test_offline.py`), standalone tool checker (`src/check_tools.py`), and 11 recorded LLM scenarios (`docs/test_logs.md`).

---

## 2. Problems Identified
1. **Artificial single-tool-per-turn restriction (`src/agent.py`):** `tool_node` blocked any 2nd+ tool call in the same iteration (`"Not executed: one tool per iteration."`), and `SYSTEM` instructed `"One tool call per turn."`
2. **RAG document gaps (`data/docs/`):** Missing dedicated coverage for Customer Segmentation, Churn Prevention Strategies, Customer Complaints & Escalation, and Discount Policies.
3. **No standalone reproducible ingestion script:** `src/rag.py` only had a basic `upsert()` without backup, change detection, orphan cleanup, or post-ingestion verification.
4. **Scenario coverage gaps (`src/run_scenarios.py`):** Missing explicit scenarios for RAG-only complaint handling, RAG-only strategy comparison, Neo4j-only ineligibility explanation, retrieval failure on an uncovered policy, and complex cancellation handling.
5. **README inaccuracies & omissions (`README.md`):** Incorrectly stated `"Command-line only."` despite `src/app.py` existing, and lacked detailed dataset, ChromaDB persistence, and Streamlit documentation.

---

## 3. Improvements Implemented
- **LangGraph Multi-Tool & Grounding (`src/agent.py`):**
  - Removed the artificial `n > 0` block in `tool_node` so multiple independent tools requested by the LLM execute in the same iteration while preserving `MAX_ITERATIONS = 5` on LLM rounds.
  - Updated `SYSTEM` prompt with explicit grounding rules: never claim an unexecuted tool was run, explain offer eligibility/ineligibility using exact `find_offers` requirements/failed fields, and clearly report when retrieved documents do not answer a question.
- **RAG Knowledge Base Expansion (`data/docs/`):** Added 4 clearly simulated policy documents.
- **Reproducible Ingestion (`src/ingest_documents.py`):** Added controlled ingestion with automatic `chroma_db/` backup (`backups/chroma_db_20261130_213810/`), `doc_hash` change detection, orphan chunk cleanup, chunk count reporting, and post-ingestion retrieval verification.
- **Scenario & Test Expansion (`src/run_scenarios.py`, `tests/test_offline.py`):** Expanded scenarios from 11 to 16 and added an offline test for multi-tool execution in a single iteration.
- **Documentation (`README.md`):** Rewrote with all 14 required sections and removed the `"Command-line only"` inaccuracy.

---

## 4. New Documents Added (4)
1. `data/docs/customer_segments.md`
2. `data/docs/churn_prevention_strategies.md`
3. `data/docs/complaints_and_escalation.md`
4. `data/docs/discount_policy.md`

---

## 5. Total Documents Indexed
- **14** Markdown documents in `data/docs/`.

---

## 6. RAG Chunk Count
- **24** chunks stored in the persistent `policies` collection in `chroma_db/`.

---

## 7. Retrieval Test Results
- `src/ingest_documents.py` post-ingestion verification (**PASS**):
  - `'AutoPay credit requirements'` → `['offer_autopay.md', 'customer_segments.md', 'churn_prevention_strategies.md']`
  - `'customer complaint escalation'` → `['complaints_and_escalation.md', 'service_guidelines.md', 'complaints_and_escalation.md']`
  - `'churn risk high'` → `['churn_prevention_strategies.md', 'retention_policy.md', 'churn_prevention_strategies.md']`
- `src/check_tools.py` ChromaDB check (**PASS**):
  - `'credit for automatic payment'` → `offer_autopay.md` (distance `0.244`), `customer_segments.md` (`0.461`), `churn_prevention_strategies.md` (`0.616`)
  - Empty query `' '` → `{"ok": false, "error": "Query is empty"}`

---

## 8. Agent Scenario Count
- **16** scenarios defined in `src/run_scenarios.py` (11 original + 5 new).
- `docs/test_logs.md` retains the **11** previously executed live-LLM scenarios (not overwritten because no `.env` / LLM API key is present in this environment).

---

## 9. Iteration Behavior Verification
- Verified in `tests/test_offline.py` (**PASS**):
  - `MAX_ITERATIONS = 5` enforced; 5th iteration unbinds tools and passes `tool_results` as plain-text JSON.
  - Early termination when no tool is needed (`iteration == 1`).
  - Counter resets cleanly across consecutive requests on the same `InMemorySaver` thread.
  - Multiple tools in a single iteration (`multi` test: 2 tool calls in 1 round → `iteration == 2`, `len(tool_results) == 2`).
  - Tool errors (`no_such_tool`, invalid `Contract`) and LLM exceptions (`ConnectionError`) handled without crashing.

---

## 10. Number of Tool Calls per Scenario (from `docs/test_logs.md`, 11 recorded live runs)
| # | Scenario | Iterations | Tool Calls |
|---|---|---|---|
| 1 | Prediction only | 2 | 1 (`predict_churn`) |
| 2 | Policy question | 2 | 1 (`search_policies`) |
| 3 | Eligible offers | 2 | 1 (`find_offers`) |
| 4 | Multi-step | 5 | 4 (`predict_churn`, `find_offers`, 2× `search_policies`) |
| 5 | Follow-up what-if | 2 | 1 (`predict_churn`) |
| 6 | Missing information | 2 | 1 (`predict_churn` error → asks user) |
| 7 | Unknown customer | 2 | 1 (`predict_churn` error → asks user) |
| 8 | Invalid value | 2 | 1 (`predict_churn` error → asks user) |
| 9 | Neo4j unavailable | 3 | 2 (`find_offers` failures → graceful message) |
| 10 | Iteration limit | 5 | 4 (2× `predict_churn`, 2× `find_offers` → reports found + unresolved) |
| 11 | Out of scope | 1 | 0 (early termination) |

*Scenarios 12–16 in `src/run_scenarios.py` are ready to run once `.env` is configured.*

---

## 11. ML Test Results
- **Status: PASS**
- Verified in `tests/test_offline.py` and `src/check_tools.py`:
  - `predict_churn(customer_id="7590-VHVEG")` → `ok: True`, `churn_score: 0.806`, `will_churn: True`, `risk: "high"`.
  - Invalid ID, missing features, invalid categorical `Contract="weekly"`, and negative `tenure=-5` all return `ok: False` with structured error messages.

---

## 12. Neo4j Verification Status
- **Mocked Eligibility Logic: PASS** (`tests/test_offline.py` verifies `find_offers` returns `["OFF2", "OFF3", "OFF6"]` for `7590-VHVEG` and `missing` fields when empty).
- **Live Neo4j Connection: NOT TESTED** (`src/check_tools.py` returned `KeyError: 'NEO4J_URI'` because `.env` is not configured in this workspace).

---

## 13. LLM Integration Status
- **LangGraph Workflow with Mocked LLM: PASS** (`tests/test_offline.py`).
- **Live LLM Execution (`src/run_scenarios.py`): NOT TESTED** in this session (no `.env` / API key in workspace; previous 11-scenario run is preserved in `docs/test_logs.md`).

---

## 14. CLI and Streamlit Verification
- **Syntax / Compile Check (`py_compile`): PARTIAL (PASS for syntax)** — all 12 files in `src/` compiled cleanly with `.venv\Scripts\python.exe -m py_compile`.
- **Interactive Runtime Execution (`main.py`, `app.py`): NOT TESTED** (requires `.env` with `LLM_MODEL` and API key for live chat).

---

## 15. Files Modified and Created
- **Created:**
  - `AUDIT_REPORT.md`
  - `FINAL_AUDIT_REPORT.md`
  - `src/ingest_documents.py`
  - `data/docs/customer_segments.md`
  - `data/docs/churn_prevention_strategies.md`
  - `data/docs/complaints_and_escalation.md`
  - `data/docs/discount_policy.md`
  - `backups/chroma_db_20261130_213810/` (automatic pre-ingestion backup)
  - `.venv/` (local Python 3.12 virtual environment, gitignored)
- **Modified:**
  - `src/agent.py` (multi-tool support in `tool_node`, enhanced grounding in `SYSTEM`)
  - `src/run_scenarios.py` (expanded from 11 to 16 scenarios)
  - `tests/test_offline.py` (added multi-tool iteration test)
  - `README.md` (updated all 14 sections, fixed `"Command-line only"` claim)
  - `chroma_db/` (updated to 14 documents / 24 chunks)

---

## 16. Remaining Limitations
- No `.env` file or live Neo4j instance is configured in this workspace, so live Neo4j seeding/querying and live LLM runs for scenarios 12–16 could not be executed here.
- Conversation memory (`InMemorySaver`) is ephemeral per session.
- All policies and offers are fictional/simulated for academic purposes.

---

## Component Status Summary
| Component | Status | Notes |
|---|---|---|
| ML Classification (`train.py`, `ml_tool.py`, `churn.joblib`) | **PASS** | Verified via `test_offline.py` and `check_tools.py` |
| Vector RAG (`rag.py`, `ingest_documents.py`, `chroma_db/`) | **PASS** | 14 docs, 24 chunks ingested & retrieval verified |
| Neo4j Eligibility Logic (`graph_tool.py`) | **PARTIAL** | Mocked logic PASS; live Neo4j server NOT TESTED (no `.env`) |
| LangGraph Agent (`agent.py`, `tools.py`) | **PASS** | Offline mocked workflow, multi-tool, limits, & errors PASS |
| Live LLM Integration (`run_scenarios.py`) | **NOT TESTED** | No `.env` / API key in workspace; 11 prior logs in `docs/test_logs.md` |
| CLI & Streamlit (`main.py`, `app.py`) | **PARTIAL** | `py_compile` PASS; interactive runtime NOT TESTED (no `.env`) |
| Documentation & Deliverables (`README.md`, reports) | **PASS** | Updated and verified |
