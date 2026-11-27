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
