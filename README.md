# Customer Churn Retention Agent (Project 6)
An LLM-powered customer retention assistant built with **LangGraph**. It combines a **scikit-learn** churn classifier, **ChromaDB** policy search (RAG) and a **Neo4j** offer knowledge graph.

> **Educational project:** offers, segments and policies are fictional. Churn scores are model estimates, not certainties.

![Architecture](docs/architecture.png)

## 1. How the agent works
`src/agent.py` builds a LangGraph `StateGraph` with two nodes and one conditional edge:
- **`agent` (LLM node):** increments `iteration` (max 5), reads the request and earlier tool results, and chooses one action: call tool(s), ask the user for missing information, or give the final answer. On iteration 5 the tools are unbound and the collected `tool_results` are passed as JSON so the model reports what it found and what is unresolved.
- **`tools` (tool node):** runs the requested tools, catches every error (returns `{"ok": false, ...}` instead of crashing), logs each call and returns JSON as a `ToolMessage`.
- **Routing:** tool calls and `iteration < 5` go to `tools`, anything else ends. The agent can stop after 1 iteration; it never runs a fixed number of calls.
- **State:** `messages`, `tool_results`, `iteration` (reset for every user request).

## 2. The three tools
| Tool | Backend | Input | Output |
|---|---|---|---|
| `predict_churn` | scikit-learn `LogisticRegression` pipeline (`models/churn.joblib`) | `customer_id` and/or `features` (features override stored values = what-if) | `churn_score`, `will_churn`, `risk` (low/medium/high), `profile` |
| `search_policies` | LangChain RAG over ChromaDB (`chroma_db/`, collection `policies`) | `query` | top 3 passages with `source` file and `distance` |
| `find_offers` | Neo4j graph (see schema) | `customer_id`/`features` for eligibility, or `offer_name`/`segment`/`reason` to explore the graph | `eligible` / `not_eligible` with `failed` conditions, or matching `offers` with segment, plans, requirements |

**RAG pipeline (`src/rag.py`)**: one LangChain `Document` per file in `data/docs/` -> `RecursiveCharacterTextSplitter` (600 characters, 100 overlap) -> embeddings with the all-MiniLM-L6-v2 model through the LangChain `Embeddings` interface (`MiniLMEmbeddings`, runs on ChromaDB's ONNX runtime, no PyTorch needed) -> `langchain_chroma.Chroma` vector store (persistent, cosine) -> `similarity_search_with_score` returns the top passages with their source file and distance. `rag.retriever` exposes the same store as a LangChain retriever.

**Neo4j schema**: `(Offer)-[:TARGETS]->(Segment)`, `(Offer)-[:APPLIES_TO]->(Plan)`, `(Segment)-[:CAN_USE]->(Plan)`, `(Offer)-[:REQUIRES]->(Requirement)`, `(Offer)-[:ADDRESSES]->(Reason)`. The offers, filters and relationships are queried with Cypher (`QUERY` in `src/graph_tool.py`); the customer's values are then compared with each offer's requirements.

## 3. Dataset
`data/telco.csv`: Telco Customer Churn, 7,043 customers, target `Churn` (Yes/No), 19 features. 11 blank `TotalCharges` (all `tenure = 0`) are set to 0. The 14 policy documents in `data/docs/` are fictional.

## 4. Setup (Python 3.11 or 3.12)
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows      (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
```
Edit `.env`: set `LLM_MODEL`, the matching API key (e.g. `GOOGLE_API_KEY`) and the Neo4j values.
The first embedding (during ingestion) downloads a small embedding model (~80 MB), so internet is needed once.

**Neo4j 5.x** (choose one):
- Docker: `docker compose up -d` (uses the credentials already in `.env.example`; browser at http://localhost:7474).
- Neo4j Desktop or AuraDB: create a database and put its URI and password in `.env`.

## 5. Build the artifacts
Run from the project root:
```bash
python src/train.py               # trains and saves models/churn.joblib (prints report and ROC-AUC)
python src/ingest_documents.py    # loads and splits data/docs, embeds into chroma_db/ (LangChain Chroma), verifies retrieval
python src/graph_tool.py          # seeds Neo4j (creates constraints, nodes, relationships)
```
The same graph is available as plain Cypher in `neo4j/setup.cypher` (paste into Neo4j Browser or run `cypher-shell -f neo4j/setup.cypher`). Regenerate it with `python src/graph_tool.py --export`.
Model metrics (20% stratified split): ROC-AUC 0.84, recall 0.78, precision 0.50, accuracy 0.74. Accuracy is not graded.

## 6. Run the agent
```bash
python src/main.py            # command line chat (type exit to quit)
streamlit run src/app.py      # web chat with an expandable "Agent steps" panel
streamlit run src/view_db.py  # browse the ChromaDB chunks
```
Example questions:
- ML: `Will customer 7590-VHVEG leave?` / `What if customer 7590-VHVEG signs a two year contract?`
- RAG: `What does the AutoPay credit require?`
- Neo4j: `Which offers can customer 7590-VHVEG get?` / `Which offers address technical problems?`
- Multi-tool: `Assess customer 7590-VHVEG and draft a retention message.`
- Missing info: `Will a new customer with tenure 3 churn?` (the agent asks for the rest)

## 7. Testing (run in this order)
| Step | Command | Needs | What it proves |
|---|---|---|---|
| 1 | `python tests/test_offline.py` | nothing | agent loop (5-iteration limit, early stop, errors, multi-tool), graph eligibility and exploration logic, Cypher export |
| 2 | `python src/check_tools.py` | Neo4j seeded, model downloaded | each tool alone: PASS/FAIL list |
| 3 | `python src/main.py` or Streamlit | LLM key + Neo4j | the integrated agent |
| 4 | `python src/run_scenarios.py` | LLM key + Neo4j | runs 18 scenarios and writes `docs/test_logs.md` |

Every iteration (number, selected action, tool input, tool output) is logged to `logs/agent.log` and copied into `docs/test_logs.md`.

## 8. Project map
| Requirement | Files |
|---|---|
| Data preparation | `src/train.py`, `src/rag.py` (loading and splitting), `src/ingest_documents.py` |
| ML tool | `src/ml_tool.py` (+ `models/churn.joblib`) |
| ChromaDB tool (LangChain RAG) | `src/rag.py` (+ `chroma_db/`, `data/docs/`) |
| Neo4j tool | `src/graph_tool.py`, `neo4j/setup.cypher`, `docker-compose.yml` |
| LangGraph agent | `src/agent.py`, `src/tools.py` |
| Interface | `src/main.py`, `src/app.py` |
| Tests and logs | `tests/test_offline.py`, `src/check_tools.py`, `src/run_scenarios.py`, `docs/test_logs.md` |
| Diagram | `docs/architecture.png` (`docs/make_diagram.py`) |
| Neo4j graph picture | `docs/neo4j_graph_screenshot.png` (retake after re-seeding: `MATCH (n)-[r]->(m) RETURN n,r,m`) |

## 9. Known limitations
- Conversation memory (`InMemorySaver`) resets when the program restarts.
- `churn_score` comes from a class-balanced model; it is a score, not a calibrated probability.
- On iteration 5 the agent must answer without tools, so a request can use at most 4 tool rounds.
- Offers, segments and policies are simulated.
