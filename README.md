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
