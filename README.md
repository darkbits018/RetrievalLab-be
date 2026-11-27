# Retrieval Lab Backend

Backend for document ingestion, configurable retrieval pipelines, and benchmark evaluation.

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
