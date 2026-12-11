# RedString

RedString turns scattered documents into a detective corkboard stored in one portable Relate (`.rl`) file—tracing hidden multi-hop trails, flagging contradictions, and citing exact quotes.

> Built for the **Relate by Neo4j Hackathon ("Context, Connected")**.

---

## Use case

Journalists, compliance analysts, and researchers investigating complex cases (such as municipal contract procurement, corporate due diligence, or whistleblower leaks) deal with evidence scattered across minutes, corporate filings, press releases, audits, and PDFs. Keyword search and plain vector RAG retrieve isolated paragraphs, missing **multi-hop chains across intermediaries** and **contradictions between documents**.

RedString solves this by pinning every extracted entity, relationship, and factual claim onto an interactive noir detective corkboard—backed by exact verbatim source quotes—where the relationships that matter are:
- **Financial & control trails** (`CONTRACTED_WITH`, `SUBCONTRACTED_TO`, `TRANSFERRED_TO`, `PAID`, `CONTROLS`) across shell companies, consulting firms, and private trusts.
- **Hidden personal & event links** (`CHAIRED`, `LOBBIED_FOR`, `MET_WITH`, `SECRETLY_MET`, `ATTENDED`) showing undisclosed conflicts of interest.
- **Provenance & factual conflicts** (`MENTIONS`, `ASSERTS`, `ABOUT`, `CONTRADICTS`) linking every claim back to its source document and flagging timeline or testimony contradictions automatically.

---

## How it uses Relate

- **Mode:** **Single file** (`data/harborview_case.rl` committed in this repo; copied to `data/active_case.rl` at runtime so interactive edits never dirty the committed sample store).
- **Why this mode:** Investigative cases need to be portable, local-first, and inspectable with zero infrastructure. A single `.rl` file works like "SQLite for graphs"—users can export their entire investigation (`Export .rl`), email or commit it, reload any `.rl` case (`Load .rl`), and judges can open `data/harborview_case.rl` directly with `relate-db` without running Docker or a database server.
- **What the graph models:**
  - **Nodes:** `Person`, `Organization`, `Event`, `Document`, `Claim`
  - **Edges:** Investigative & financial links (`PAID`, `TRANSFERRED_TO`, `CONTROLS`, `SUBCONTRACTED_TO`, `CONTRACTED_WITH`, `AWARDED_TO`, `SECRETLY_MET`, `MET_WITH`, `LOBBIED_FOR`, `MANAGES`, `LEADS`, `CHAIRED`, `ATTENDED`, `FILED_PROTEST_WITH`, `SUPERVISES`, `SERVES_ON`, `BID_ON`) carrying `evidence_quote`, `doc_id`, `date`, and `amount` properties, plus provenance edges (`MENTIONS`, `ASSERTS`, `ABOUT`) and red-flag `CONTRADICTS` edges with a `reason`.
- **Live Cypher powering the app (visible in the built-in Relate Cypher X-Ray panel):**
  - Multi-hop investigative & financial trail finder (`MATCH p = (a {id: $source_id})-[rels*1..5]-(b {id: $target_id}) ...` prioritizing financial/control chains and avoiding trivial `Document` co-mention shortcuts)
  - Contradiction detector (`MATCH (c1:Claim)-[r:CONTRADICTS]->(c2:Claim) ...`)
  - Bridge intermediary hub detector (degree centrality over investigative links)
  - Single-source uncorroborated claim detector (`WHERE size(doc_ids) = 1`)
  - Graph-grounded Q&A (`POST /api/ask`) combining Relate subgraph retrieval with optional Gemini 2.5 Flash synthesis (plus a zero-API-key deterministic graph fallback)

---

## Setup and run

Works out of the box in **under 60 seconds with NO API key required** (full Demo Mode included).

### Prerequisites
- Python **3.10+**
- Node.js **18+** & npm

### Install
```bash
# 1. Backend (Python + Relate embedded graph DB + FastAPI)
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt

# 2. Frontend (React + Vite + Cytoscape.js)
npm --prefix frontend install
```

### Run (one command)
```bash
./start.sh
```
*(Or run in two terminals:)*
```bash
PYTHONPATH=backend backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
npm --prefix frontend run dev
```

Open **http://localhost:5173** in your browser.

> **Optional — Live Gemini 2.5 Flash Extraction & Q&A:** Copy `backend/.env.example` to `backend/.env` and set `GEMINI_API_KEY=...` to enable live structured extraction on custom pasted text or uploaded `.txt`/`.md`/`.pdf` files. Without a key, RedString runs cleanly in Zero-Key Demo Mode with heuristic text extraction and deterministic graph Q&A.

### Reach a first result (60-second judge walkthrough)
1. **Explore the initial corkboard (*"The Harborview Transit Contract"*):** 5 public filings are pre-loaded from `data/harborview_case.rl` showing **0 contradictions** and only the public contract link between Deputy Mayor **Marcus Vance** and Cayman subcontractor **Bluewater Holdings Ltd.**
2. **Click `Drop Leaked Memo`:** Ingests the whistleblower memo into Relate live, immediately flagging **2 contradictions** in **Red Flags** (*Timeline Conflict* + *Testimony Conflict*).
3. **Open the `Link` tab → click `Vance → Bluewater (Money Trail)`:** Relate traces and spotlights the hidden **3-hop financial trail**:
   `Marcus Vance → Vance Family Trust → Meridian Advisory LLC → Bluewater Holdings Ltd.`
4. **Click any pinned Polaroid, folder, or red string:** Opens the floating **Case Dossier** drawer with verbatim source quotes and document links.
5. **Open the `Ask` tab:** Click a starter question (e.g., *"Are there any contradictions or alibi conflicts?"*) for a cited answer + board spotlight.
6. **Expand `Relate Cypher X-Ray`** at the bottom to inspect every live Relate Cypher query, parameter, row count, and millisecond latency.
7. **Click `Export .rl`** to download the live portable single-file Relate graph.

---

## Where the data lives

- **Committed persistent Relate store:** [`data/harborview_case.rl`](data/harborview_case.rl) (single-file Relate database pre-seeded with 22 nodes and 47 edges across 5 public filings; reproducible anytime via `PYTHONPATH=backend backend/.venv/bin/python -m app.seed`).
- **Runtime working copy:** `data/active_case.rl` (auto-copied from `data/harborview_case.rl` on first launch and gitignored so demo resets and custom uploads keep the committed `.rl` store clean).

### Inspect `data/harborview_case.rl` directly with Relate
```bash
backend/.venv/bin/python -c "
import relate
db = relate.connect('data/harborview_case.rl')
print('Nodes by label:', db.execute('MATCH (n) RETURN labels(n)[0] AS label, count(n) AS count').data())
print('Financial links:', db.execute('MATCH (a)-[r]->(b) WHERE r.amount IS NOT NULL RETURN a.name AS from, type(r) AS rel, b.name AS to, r.amount AS amount').data())
db.close()
"
```

---

## Running automated tests

```bash
PYTHONPATH=backend backend/.venv/bin/pytest -v backend/tests
```

Covers `.rl` seeding, multi-hop financial path discovery, contradiction detection, multithreaded FastAPI thread-affinity safety, `.rl` export/import round-trips, and all REST API endpoints.

---

## Project structure

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI server & REST endpoints
│   │   ├── db.py            # Thread-safe RedStringDB wrapper over relate.connect()
│   │   ├── seed.py          # "The Harborview Transit Contract" seed & leaked memo fixture
│   │   ├── extractor.py     # Structured entity/claim/contradiction extraction (Gemini + fallback)
│   │   ├── qa.py            # Graph-grounded Q&A engine with source citations
│   │   └── models.py        # Pydantic API & extraction schemas
│   ├── tests/               # Pytest unit & API integration tests
│   ├── .env.example
│   └── requirements.txt
├── data/
│   └── harborview_case.rl   # Committed single-file Relate store for direct inspection
├── frontend/                # React + TypeScript + Vite + Tailwind + Cytoscape.js noir corkboard
├── start.sh                 # One-command launcher
└── README.md
```
