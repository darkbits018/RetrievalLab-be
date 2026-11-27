# Backend development guide

## Project map

```text
app/
  api/v1/routes/   HTTP route handlers
  core/            environment-backed settings
  evaluation/      ranking metrics
  ingestion/       PDF, DOCX, and Markdown extraction
  retrieval/       chunking and keyword/vector/hybrid rankers
  schemas/         Pydantic API contracts
  services/        document, retrieval, generation, and persistence workflows
tests/             standard-library unittest coverage
data/              local runtime storage (generated; do not commit documents)
```

## Start and inspect

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Use `/docs` to inspect and call the API. Settings come from process environment variables and the local `.env` file. `.env.example` is the safe template; copy it to `.env` and put credentials there.

## Checks

```powershell
python -m unittest discover -s tests -v
python -m compileall -q app tests
```

Tests use deterministic stand-ins for optional model/provider behavior where needed. They do not establish quality of a real downloaded embedding model, OCR engine on varied scans, or an external LLM provider.

## Implementation notes

- Keep route handlers thin; put domain logic in `app/services/` and validation in Pydantic schemas.
- Text offsets are Python string indices in the stored extracted text. Keep extraction and evaluation-label semantics aligned.
- Cloudflare Workers AI embeddings use account 1 (`CLOUDFLARE_EMBEDDING_ACCOUNT_ID` and `CLOUDFLARE_EMBEDDING_API_TOKEN`). Account 2 (`CLOUDFLARE_LLM_ACCOUNT_ID` and `CLOUDFLARE_LLM_API_TOKEN`) handles chat generation and faithfulness judging. `EMBEDDING_PROVIDER=local` selects the optional sentence-transformer path.
- Embedding files are keyed by provider/model and refreshed if the chunk text digest changes. Separate UTC-day Neuron reservation counters protect the two accounts. Keep this local demo to one backend process; counters cannot account for other apps using either Cloudflare account.
- Evaluation data and embeddings use local JSON/NumPy-style artifacts; these stores are intended for a single local demo, not concurrent multi-user production deployments.
- Answer generation expects OpenAI-compatible chat completions. The response is parsed as JSON; provider-specific structured output variations may need an adapter.
- Keep real credentials and uploaded customer documents out of Git.
