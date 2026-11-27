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
- `POST /api/v1/evaluation/run` — compare retrieval strategies against labeled passages and save the run.
- `POST/GET /api/v1/evaluation/benchmarks` — save and list reusable benchmark datasets.
- `POST /api/v1/evaluation/benchmarks/{id}/run` — rerun a saved dataset.
- `GET /api/v1/evaluation/runs` — list saved evaluation history.
- `POST /api/v1/answers` — generate an evidence-grounded answer with verified citations and a semantic faithfulness estimate.

Strategies are `keyword` (BM25-style lexical ranking), `vector` (dense semantic similarity), and `hybrid` (reciprocal rank fusion). Vector retrieval uses the configured sentence-transformer model; its first run downloads the model if it is not already cached. Set `EMBEDDING_MODEL` or `EMBEDDING_DEVICE` to change model or device. Chunk sizing is configurable with `CHUNK_SIZE` and `CHUNK_OVERLAP`.

Evaluation cases provide a query and relevant character ranges in uploaded documents (offsets refer to extracted text from the document detail endpoint). The runner compares selected strategies with Recall@k, Precision@k, MRR, nDCG@k, and mean query latency. Benchmark definitions and run results are stored as JSON under `EVALUATION_STORAGE_DIR` (default `data/evaluations`). Responses include a run ID and timestamp.

Answer generation uses an OpenAI-compatible chat completions endpoint. Configure `LLM_BASE_URL`, `LLM_MODEL`, and optionally `LLM_API_KEY`. The response reports retrieved evidence citations, quote verification, citation precision, evidence coverage, retrieval and generation latency, and provider token counts when supplied. A second model request extracts factual claims and estimates the fraction supported by retrieved evidence. Set `FAITHFULNESS_JUDGE_MODEL` for a separate judge; otherwise `LLM_MODEL` is used. This incurs an additional provider call per non-empty answer. Treat the score as a model-based estimate rather than human-verified ground truth.

Markdown headings and DOCX heading styles are retained in chunk `section_path` metadata. PDF chunks carry source page numbers based on overlap with extracted page spans. Near-empty PDF pages use RapidOCR when `ENABLE_PDF_OCR=true` (default); set it to `false` to skip OCR.

Uploads and extracted text are stored under `data/documents/` by default. Embeddings are cached per document and model under `data/embeddings/`, and are recomputed when chunk text changes. Configure `STORAGE_DIR`, `EMBEDDING_STORAGE_DIR`, `EVALUATION_STORAGE_DIR`, `MAX_UPLOAD_BYTES`, and comma-separated `CORS_ORIGINS` for storage, upload limits, and allowed frontend origins.

## Structure

- `app/api/v1/` — versioned HTTP endpoints
- `app/core/` — configuration, logging, shared dependencies
- `app/schemas/` — request and response models
- `app/services/` — application workflows
- `app/ingestion/` — parsing and document normalization
- `app/retrieval/` — interchangeable retrieval strategies
- `app/evaluation/` — metrics and benchmark runner
- `app/db/` — persistence and database access
- `tests/` — unit and API integration tests (run with `py -m unittest discover -s tests -v`)
- `scripts/` — development and maintenance scripts
