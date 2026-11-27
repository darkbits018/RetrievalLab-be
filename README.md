# Retrieval Lab Backend

FastAPI service for document ingestion, retrieval experiments, answer comparison, and repeatable retrieval benchmarks. The service is designed to run locally alongside the [Retrieval Lab frontend](https://github.com/darkbits018/RetrievalLab-fe).

## What it does

- Accepts PDF, DOCX, and Markdown uploads and extracts searchable text.
- Preserves Markdown/DOCX headings as section paths and maps PDF text back to page numbers. Optional OCR handles scanned or nearly empty PDF pages.
- Runs keyword, Cloudflare-hosted dense vector, and hybrid retrieval against the same query and selected documents.
- Generates cited answers through an OpenAI-compatible chat completions API and reports citation and model-judged faithfulness signals.
- Evaluates retrieval against labeled text spans with Recall@k, Precision@k, MRR, nDCG@k, and latency.
- Persists uploaded documents, embedding caches, benchmark definitions, and run history as local files.
- Isolates browser workspaces; temporary guest data expires automatically, with optional OIDC sign-in to retain a workspace.

## Requirements

- Python 3.10 or newer.
- pip and an internet connection for installing dependencies and calling Cloudflare Workers AI embeddings.
- A second Cloudflare account for answer generation and faithfulness scoring (free-tier quota tracked separately from embeddings).

## Quick start

From this repository root, in PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

The API listens at `http://localhost:8000`. Interactive Swagger docs are at `http://localhost:8000/docs`; health is at `http://localhost:8000/api/v1/health`.

Cloudflare embeddings are enabled by default. Use account 1's embedding credentials for vector or hybrid retrieval. Answer comparison uses account 2's separate Cloudflare credentials and the Gemma 4 model. Keyword retrieval needs no model credentials. Local sentence-transformer embeddings remain available by setting `EMBEDDING_PROVIDER=local` and installing `requirements-local-embeddings.txt`.

## Configuration

Settings are read from the process environment and a local `.env` file. Copy `.env.example` to `.env`, add your Cloudflare credentials, and restart the API. Keep `.env` private; do not commit real API keys.

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_NAME` | `Retrieval Lab API` | API title |
| `APP_VERSION` | `0.1.0` | API version |
| `APP_ENV` | `development` | Environment label |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:5173,http://localhost:5176` | Comma-separated browser origins allowed to call the API |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1,testserver` | Allowed HTTP Host header values; use explicit deployment hostnames |
| `SESSION_SECRET` | random per-process development key | Signs workspace and CSRF tokens; set a stable high-entropy secret in production |
| `SESSION_COOKIE_SECURE` | `false` | Set `true` behind HTTPS in production |
| `ANONYMOUS_WORKSPACE_TTL_HOURS` | `24` | Guest workspace inactivity retention window |
| `AUTH_OIDC_ISSUER` | empty | OIDC issuer URL; set all OIDC values to enable sign-in |
| `AUTH_OIDC_CLIENT_ID` | empty | OIDC client ID |
| `AUTH_OIDC_CLIENT_SECRET` | empty | OIDC client secret |
| `AUTH_OIDC_REDIRECT_URI` | localhost callback | Registered OIDC callback URL |
| `PUBLIC_APP_URL` | `http://localhost:5176` | Frontend URL after successful sign-in |
| `STORAGE_DIR` | `data/documents` | Uploaded document and extracted text storage |
| `MAX_UPLOAD_BYTES` | `20971520` | Maximum upload size (20 MiB) |
| `CHUNK_SIZE` | `900` | Target chunk size in characters |
| `CHUNK_OVERLAP` | `120` | Character overlap between adjacent chunks |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Sentence-transformer model for vector retrieval |
| `EMBEDDING_DEVICE` | `cpu` | Sentence-transformer device, for example `cpu` or `cuda` |
| `EMBEDDING_PROVIDER` | `cloudflare` | `cloudflare` (default) or `local` |
| `CLOUDFLARE_EMBEDDING_ACCOUNT_ID` | empty | Account 1 ID for embeddings |
| `CLOUDFLARE_EMBEDDING_API_TOKEN` | empty | Account 1 API token with Workers AI permission |
| `CLOUDFLARE_EMBEDDING_MODEL` | `@cf/baai/bge-small-en-v1.5` | Workers AI embedding model |
| `CLOUDFLARE_DAILY_NEURON_BUDGET` | `8000` | App-side daily estimated Neuron ceiling (maximum 10,000) |
| `CLOUDFLARE_LLM_ACCOUNT_ID` | empty | Separate account 2 ID for answer generation and judging |
| `CLOUDFLARE_LLM_API_TOKEN` | empty | Account 2 API token with Workers AI permission |
| `LLM_MODEL` | `@cf/google/gemma-4-26b-a4b-it` | Cloudflare model for answer generation |
| `FAITHFULNESS_JUDGE_MODEL` | `LLM_MODEL` | Cloudflare model for faithfulness judging |
| `CLOUDFLARE_LLM_DAILY_NEURON_BUDGET` | `8000` | Independent estimated daily cap for account 2 |
| `LLM_MAX_OUTPUT_TOKENS` | `768` | Per-response output limit used in quota reservations |
| `EMBEDDING_STORAGE_DIR` | `data/embeddings` | Persistent embedding cache location |
| `ENABLE_PDF_OCR` | `true` | Run RapidOCR on PDF pages with little or no extracted text |
| `LLM_BASE_URL` | constructed from account 2 | Optional override for a compatible API; keep unset for Cloudflare quota enforcement |
| `LLM_API_KEY` | empty | Generic provider fallback; account 2 uses `CLOUDFLARE_LLM_API_TOKEN` |
| `EVALUATION_STORAGE_DIR` | `data/evaluations` | Saved benchmark definitions and evaluation runs |

The `.env.example` file lists these variables. Do not commit real API keys. Embedding and LLM requests use separate credentials and separate UTC-day counters. Each counter estimates Neurons from UTF-8 prompt bytes and configured model rates, reserves before sending, and rejects calls that would exceed its 8,000-Neuron default cap. Cloudflare currently provides 10,000 Neurons/day per account, shared across that account's AI calls; the 2,000-Neuron headroom helps account for estimation differences. Counters are local to one backend process and cannot see usage by other apps or processes on either account. Cloudflare resets daily at 00:00 UTC.

## API overview

All endpoints are prefixed with `/api/v1`. Request and response schemas, including interactive examples, are available at `/docs` and `/openapi.json`.

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Service health |
| `GET` | `/session` | Start/inspect an isolated workspace and obtain a CSRF token |
| `GET` | `/auth/login` | Optional OIDC sign-in; promotes guest workspace |
| `GET` | `/auth/callback` | OIDC callback |
| `POST` | `/auth/logout` | End the signed-in browser session |
| `POST` | `/documents` | Upload one PDF, DOCX, or Markdown file (`multipart/form-data`, field `file`) |
| `GET` | `/documents` | List stored document metadata |
| `GET` | `/documents/{document_id}` | Return document metadata and extracted text |
| `POST` | `/retrieval/search` | Retrieve ranked chunks with `keyword`, `vector`, or `hybrid` strategy |
| `POST` | `/answers` | Generate an evidence-grounded answer with citations and judge metrics |
| `POST` | `/evaluation/run` | Evaluate strategies against submitted labeled cases and save the run |
| `POST` | `/evaluation/benchmarks` | Save a reusable benchmark definition |
| `GET` | `/evaluation/benchmarks` | List saved benchmarks |
| `GET` | `/evaluation/benchmarks/{benchmark_id}` | Get one saved benchmark |
| `POST` | `/evaluation/benchmarks/{benchmark_id}/run` | Run and persist a saved benchmark |
| `GET` | `/evaluation/runs` | List saved runs (`limit` 1–500; default 100) |
| `GET` | `/evaluation/runs/{run_id}` | Get one saved run |

### Retrieval request example

```json
{
  "query": "How is retrieval quality measured?",
  "strategy": "hybrid",
  "top_k": 5,
  "document_ids": null
}
```

Set `document_ids` to restrict search to selected uploaded files; `null` searches all documents. `top_k` is 1–50 for retrieval and 1–20 for answer generation.

### Evaluation case format

Evaluation relevance is labeled as character ranges in a document's extracted text. Fetch `/documents/{id}` and use offsets into its `text` field; `start_char` is inclusive and `end_char` exclusive.

```json
{
  "cases": [{
    "id": "quality-01",
    "query": "How is retrieval quality measured?",
    "relevant_passages": [{ "document_id": "DOCUMENT_ID", "start_char": 120, "end_char": 260 }]
  }],
  "strategies": ["keyword", "vector", "hybrid"],
  "cutoffs": [1, 3, 5]
}
```

Each case needs at least one relevant passage. Case IDs must be unique within a benchmark. See [`docs/API.md`](docs/API.md) for endpoint details and [`docs/METRICS.md`](docs/METRICS.md) for metric definitions and interpretation.

## How data is stored

The default `data/` directory contains uploaded document records/text, per-model embeddings, separate Cloudflare UTC-day budget counters, and JSON benchmark/run history. These files are local development persistence, not a shared database. Back up this directory if you need to retain local experiment data; do not commit user documents or provider credentials. Account 1 receives document chunks and query text for uncached vector searches. Account 2 receives retrieved evidence and generated answers for generation and judging.

## Development

```powershell
python -m unittest discover -s tests -v
python -m compileall -q app tests
```

See [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md) for the project map, [`docs/SECURITY.md`](docs/SECURITY.md) for the privacy model and deployment boundary, and [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) for private-backend proxy and OIDC setup. OCR and LLM calls depend on their installed runtimes and configured providers; unit tests use controlled substitutes for external models.

## License

No license has been declared yet. Ask the repository owner before reusing this project outside its intended context.
