# Retrieval Lab Backend

Backend for document ingestion, configurable retrieval pipelines, and benchmark evaluation.

## Run locally

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API is available at `http://localhost:8000`; interactive API docs are at `/docs`.
Health check: `GET /api/v1/health`.

## Document API

- `POST /api/v1/documents` — upload one PDF, DOCX, or Markdown file as multipart field `file`.
- `GET /api/v1/documents` — list uploaded document metadata.
- `GET /api/v1/documents/{document_id}` — retrieve metadata and extracted text.
- `POST /api/v1/retrieval/search` — rank evidence chunks using the selected strategy.
- `POST /api/v1/evaluation/run` — compare retrieval strategies against labeled passages.
- `POST /api/v1/answers` — generate an evidence-grounded answer with verified citations.

Example retrieval request:

```json
{
  "query": "How are retrieval results evaluated?",
  "top_k": 5,
  "strategy": "keyword"
}
```

Strategies are `keyword` (BM25-style lexical ranking), `vector` (dense semantic
similarity), and `hybrid` (reciprocal rank fusion of both rankings). Vector
strategies use the configured sentence-transformer model; its first run downloads
the model if it is not already cached. Set `EMBEDDING_MODEL` or `EMBEDDING_DEVICE`
to change model or device. Chunk sizing is configurable with `CHUNK_SIZE` and
`CHUNK_OVERLAP`.

Evaluation cases provide a query and relevant character ranges in uploaded
documents (offsets refer to extracted text from the document detail endpoint).
The runner compares selected strategies with Recall@k, Precision@k, MRR, nDCG@k,
and mean query latency. It currently scores retrieval only; answer faithfulness,
citation quality, and generation cost are not included.

Answer generation uses an OpenAI-compatible chat completions endpoint. Configure
`LLM_BASE_URL` (the base URL before `/chat/completions`), `LLM_MODEL`, and
optionally `LLM_API_KEY`. The response reports retrieved evidence citations,
whether each quoted citation is an exact substring of its source chunk, citation
precision, evidence coverage, retrieval and generation latency, and provider token
counts when supplied. Exact quote verification checks citation support at the
quoted-span level; it is not a semantic faithfulness judge.

Markdown headings and DOCX heading styles are retained in chunk `section_path`
metadata; retrieval results include that path to show where evidence came from.
PDF text extraction uses heading-like Markdown lines when present and otherwise
returns chunks without inferred section paths.

Uploads and extracted text are stored under `data/documents/` by default. Set
`STORAGE_DIR`, `MAX_UPLOAD_BYTES`, or comma-separated `CORS_ORIGINS` to configure
storage, the upload limit, and allowed frontend origins. Scanned PDF OCR is not
included yet; PDFs need a usable text layer.

## Structure

- `app/api/v1/` — versioned HTTP endpoints
- `app/core/` — configuration, logging, shared dependencies
- `app/schemas/` — request and response models
- `app/services/` — application workflows
- `app/ingestion/` — parsing and document normalization
- `app/retrieval/` — interchangeable retrieval strategies
- `app/evaluation/` — metrics and benchmark runner
- `app/db/` — persistence and database access
- `tests/unit/` — unit tests
- `tests/integration/` — integration tests
- `tests/fixtures/` — evaluation and test documents
- `scripts/` — development and maintenance scripts
