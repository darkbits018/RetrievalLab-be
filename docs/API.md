# Backend API reference

The running FastAPI application is the source of truth for schemas. Browse `/docs` or `/openapi.json` after starting the service. All routes below are relative to `/api/v1`.

## Health

`GET /health` returns a small status payload for checking that the API process is reachable. It does not verify that the embedding model or an optional LLM provider is available.

## Documents

### `POST /documents`

Upload one file as multipart form field `file`. Accepted extensions: `.pdf`, `.docx`, `.md`, `.markdown`. The default size limit is 20 MiB (`MAX_UPLOAD_BYTES`). Returns the document record and extraction metadata, including page spans for PDF content.

### `GET /documents`

Returns `{ "items": [...], "total": n }`. Each record contains ID, filename, media type, byte size, extracted character count, upload timestamp, and page spans.

### `GET /documents/{document_id}`

Returns the record plus the extracted `text`. Text character offsets in evaluation labels refer to this exact string. A missing ID returns 404.

## Retrieval

### `POST /retrieval/search`

```json
{
  "query": "question text",
  "strategy": "hybrid",
  "top_k": 5,
  "document_ids": ["optional-document-id"]
}
```

Strategies: `keyword`, `vector`, `hybrid`. `document_ids` may be null to search all uploaded files. Each result includes chunk text and score, document ID/name, chunk index, extracted-text offsets, section path, and PDF source pages. Invalid strategy or document references return 422. Cloudflare embedding budget exhaustion returns 429; missing credentials or provider errors return 502.

## Answer generation

### `POST /answers`

Accepts the retrieval request fields with `top_k` limited to 1–20. Cloudflare LLM mode uses the separate account-2 credentials and constructs its OpenAI-compatible URL from `CLOUDFLARE_LLM_ACCOUNT_ID`; its current default model is `@cf/google/gemma-4-26b-a4b-it`. Each generation and judge call reserves estimated Neurons from account 2's independent daily budget before sending. Generic providers may instead use `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL`.

The response includes exact-quote citation verification, citation precision, evidence coverage, retrieval and generation latency, optional token counts, and semantic faithfulness claims/score. The judge makes a second provider call for non-empty evidence. These are diagnostic model estimates, not human-validated truth labels.

Provider unavailable or malformed responses return 502; answer generation without the required configuration returns 503. The Cloudflare LLM budget returns 429 when exhausted.

## Evaluation and benchmarks

### `POST /evaluation/run`

Runs the supplied cases and saves the result as a run. Each `relevant_passages` item has a `document_id`, inclusive `start_char`, and exclusive `end_char`, measured against extracted text returned by document detail. Defaults are all three strategies and cutoffs `[1, 3, 5]`. Case count is limited to 500.

### Benchmark endpoints

- `POST /evaluation/benchmarks`: save `{name, cases, strategies, cutoffs}`.
- `GET /evaluation/benchmarks`: list saved definitions.
- `GET /evaluation/benchmarks/{benchmark_id}`: fetch one definition.
- `POST /evaluation/benchmarks/{benchmark_id}/run`: execute and save a linked run.

### Run history

- `GET /evaluation/runs?limit=100`: newest runs and total count; `limit` must be 1–500.
- `GET /evaluation/runs/{run_id}`: fetch a saved request and its result.

Run results include per-strategy aggregate metrics and per-query measurements. Definitions and runs are JSON files in `EVALUATION_STORAGE_DIR`.

## Errors and CORS

Validation errors use FastAPI's 422 response. Missing resources return 404. Upload type and size failures return 415 and 413. Browser origins are controlled by comma-separated `CORS_ORIGINS`; include the exact frontend origin (Vite commonly uses `http://localhost:5173` or the next available port such as `http://localhost:5176`).
