# ragdocs-cite

A Retrieval-Augmented Generation (RAG) chatbot that answers questions **only** from
a client's own documentation. Every answer is grounded in retrieved, **citable**
source material, and the bot explicitly says *"this isn't covered"* when nothing
relevant is found — no hallucinated answers.

It ingests **multiple source types** (PDFs, documentation sites via sitemap, and
OpenAPI/Swagger specs), retrieves with vector search + a local cross-encoder
re-ranker, generates grounded answers with inline `[n]` citations, exposes the full
retrieval **trace**, shows a **confidence** indicator, ships an **embeddable widget**,
and records **usage analytics** (including documentation gaps).

---

## Architecture

```
            ┌──────────── Ingestion ────────────┐        ┌──────── Query pipeline (LangGraph) ────────┐
 PDF ┐      │ load → chunk → embed → upsert      │        │ embed → retrieve → re-rank → gate → answer │
 Web ┼────► │  (PyMuPDF / BeautifulSoup / YAML)  │ ─────► │   (OpenAI)  (Qdrant)  (cross-encoder)      │
 API ┘      └────────────────────────────────────┘  Qdrant└────────────────────────────────────────────┘
                                                                              │
                                                       grounded answer + citations + trace + confidence
                                                                              │
                                            React chat UI  •  embeddable widget  •  JSON API  •  analytics
```

- **Backend:** Python + FastAPI, orchestrated with **LangGraph** (so the retrieval
  trace is first-class).
- **Embeddings/Generation:** OpenAI `text-embedding-3-small` + `gpt-5-mini`
  (configurable; cheap, capable defaults).
- **Vector DB:** Qdrant (self-hosted via Docker; `:memory:` mode for tests).
- **Re-ranking:** local cross-encoder (`BAAI/bge-reranker-v2-m3`) — free, no
  per-query API cost.
- **Frontend:** React + Vite + TypeScript.
- **Analytics:** SQLite.

---

## Repository layout

```
ragdocs-cite/
├── backend/
│   ├── app/                 # FastAPI app: api/ ingestion/ retrieval/ generation/ analytics/
│   ├── scripts/             # ingest_cli.py, seed_demo.py
│   ├── sample_data/         # changelog.pdf, openapi.yaml, docs/ (+ generator)
│   ├── tests/               # offline unit/integration tests + opt-in live eval
│   ├── requirements.txt     # runtime deps
│   └── requirements-dev.txt # + pytest
├── frontend/                # React + Vite chat UI and embeddable widget
├── docker-compose.yml       # qdrant + backend + frontend
└── .env.example             # all configuration, documented
```

---

## Quick start (Docker Compose — recommended)

Prerequisites: Docker + Docker Compose, and an OpenAI API key.

```bash
# 1. Configure
cp .env.example .env
#    then edit .env and set OPENAI_API_KEY=sk-...

# 2. Launch Qdrant + backend + frontend
docker compose up --build
```

- Frontend (chat UI): http://localhost:5173
- Backend API + docs: http://localhost:8000 (Swagger UI at `/docs`)
- Qdrant dashboard: http://localhost:6333/dashboard

> Inside Docker the backend reaches Qdrant at `http://qdrant:6333` (set automatically
> by `docker-compose.yml`). Running the backend on the host instead? Use
> `QDRANT_URL=http://localhost:6333`.

### Seed the demo data

With the stack running, load the bundled sample sources (PDF changelog + OpenAPI spec):

```bash
docker compose exec backend python scripts/seed_demo.py --reset
```

Now open http://localhost:5173 and try **"How do I rotate my API key?"** (answered with
citations) versus **"What's the weather today?"** (honest refusal).

---

## Local development (without Docker)

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # or requirements-dev.txt to include pytest

# Start a Qdrant instance (Docker is easiest):
docker run -p 6333:6333 -v "$(pwd)/qdrant_storage:/qdrant/storage" qdrant/qdrant

# Run the API (reads ../.env)
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173 (proxies API calls to :8000)
```

---

## Configuration

All settings live in `.env` (see `.env.example` for the full, commented list). Key ones:

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | — | **Required.** Used for embeddings + generation. |
| `GENERATION_MODEL` | `gpt-5-mini` | Chat model. Cheaper options: `gpt-4.1-mini`, `gpt-4o-mini`. |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model. |
| `RERANK_MODEL` | `BAAI/bge-reranker-v2-m3` | Local cross-encoder (downloaded on first use). |
| `TOP_K` / `RERANK_TOP_N` | `8` / `4` | Candidates retrieved / kept after re-ranking. |
| `RELEVANCE_THRESHOLD` | `0.3` | Below this re-rank score → honest refusal. |
| `QDRANT_URL` / `QDRANT_COLLECTION` | `http://localhost:6333` / `ragdocs` | Vector DB. |
| `PUBLIC_API_KEY` | _(blank)_ | If set, required on public `/api/*` endpoints. |
| `CORS_ALLOW_ORIGINS` | `["*"]` | JSON array of allowed origins. |
| `ANALYTICS_DB_PATH` | `./data/analytics.db` | SQLite analytics file. |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Backend URL used by the frontend. |

---

## Ingesting your own documentation

Use the ingestion CLI. Sources of any type can be combined; `--reset` recreates the
collection first.

```bash
cd backend
# PDF
python scripts/ingest_cli.py --pdf path/to/manual.pdf
# Documentation site (sitemap, site root, or single page)
python scripts/ingest_cli.py --web https://docs.yoursite.com/sitemap.xml
# OpenAPI / Swagger (JSON or YAML, file path or URL)
python scripts/ingest_cli.py --openapi https://api.yoursite.com/openapi.json
# Everything at once, fresh index
python scripts/ingest_cli.py --reset \
    --pdf manual.pdf \
    --web https://docs.yoursite.com/sitemap.xml \
    --openapi openapi.yaml
```

You can also ingest via the API: `POST /ingest`.

### Trying the sample docs site

The bundled docs site is static HTML; serve it, then ingest its sitemap:

```bash
cd backend
python -m http.server 9000 --directory sample_data/docs &
python scripts/seed_demo.py --reset --docs-url http://localhost:9000/sitemap.xml
```

---

## API surface

| Method | Path | Description |
|---|---|---|
| `GET`  | `/health` | Health + active model info. |
| `POST` | `/ingest` | Ingest sources (PDF/web/OpenAPI). |
| `GET`  | `/sources` | List ingested sources and chunk counts. |
| `POST` | `/chat` | **SSE stream**: `token` events then a final `done` event (answer + citations + trace + confidence). |
| `POST` | `/api/chat` | JSON answer (one shot). Honors `PUBLIC_API_KEY` via `X-API-Key`. |
| `GET`  | `/analytics` | Aggregated usage JSON (top questions, unanswered/doc-gaps, top sources, refusal rate). |
| `GET`  | `/analytics/dashboard` | Server-rendered HTML analytics dashboard. |

Example JSON request:

```bash
curl -s http://localhost:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"question": "How do I rotate my API key?"}' | jq
```

---

## Embeddable widget

A floating chat widget can be dropped onto any site. Build the frontend, host the
static assets, then include the loader:

```html
<script
  src="https://your-host/embed.js"
  data-api-base="https://your-backend"
  defer
></script>
```

The widget loads `widget.html` in an iframe and talks to the backend's `/chat` SSE
endpoint. See `frontend/public/embed.js` and `frontend/src/widget/`.

---

## Tests

The suite is split into fast **offline** tests (no network/keys) and an opt-in
**live integration eval**.

```bash
cd backend
pip install -r requirements-dev.txt

# Offline suite (unit + API + in-memory Qdrant). Integration test auto-skips.
pytest

# Live end-to-end eval: real embeddings, Qdrant, reranker, generation.
docker compose up -d qdrant          # from repo root
OPENAI_API_KEY=sk-... pytest -m integration
```

Coverage includes: chunking, all three loaders, vector store upsert/search/filter,
confidence + refusal gate, citation building, the full LangGraph pipeline (answer vs.
refusal), the API/SSE contract, and analytics aggregation. The integration test
ingests the sample data and asserts that an answerable question is **grounded and
cited** while an off-topic question is **refused**.

---

## Optional deployment (notes)

This project is **local-first**; the following are documented but optional.

**Backend → Render or Railway**
- Deploy `backend/` (it has a `Dockerfile`). Start command:
  `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
- Set env vars from `.env` (`OPENAI_API_KEY`, `QDRANT_URL`, `QDRANT_API_KEY`,
  `GENERATION_MODEL`, `PUBLIC_API_KEY`, `CORS_ALLOW_ORIGINS`, …).
- Use **Qdrant Cloud** (free tier) for `QDRANT_URL` + `QDRANT_API_KEY`, or run Qdrant
  as a second service.
- Note: the cross-encoder reranker downloads model weights on first use — allow enough
  memory/disk, or pre-bake them into the image.

**Frontend → Vercel**
- Root directory `frontend/`, build `npm run build`, output `dist`.
- Set `VITE_API_BASE_URL` to your deployed backend URL.
- Add the frontend origin to the backend's `CORS_ALLOW_ORIGINS`.

**Persistence**
- Mount a volume for Qdrant storage and for `ANALYTICS_DB_PATH` so data survives
  restarts (the compose file already persists Qdrant locally).
```
