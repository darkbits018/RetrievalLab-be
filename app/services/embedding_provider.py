"""Remote Cloudflare embedding client with a persistent daily free-tier budget."""

import json
import math
import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import httpx
import numpy as np

from app.core.config import settings


FREE_DAILY_NEURONS = 10_000
NEURONS_PER_MILLION_TOKENS = 1_841
MAX_MODEL_INPUT_BYTES = 512
MAX_BATCH_ITEMS = 32


class EmbeddingBudgetExceeded(ValueError):
    """Raised before a remote call would exceed the configured daily budget."""


class EmbeddingProviderError(ValueError):
    """Raised when Cloudflare cannot return a usable embedding response."""


class DailyNeuronBudget:
    """Persistent local accounting for this app's Cloudflare embedding calls."""

    def __init__(self, path: Path, limit: int):
        if limit < 1 or limit > FREE_DAILY_NEURONS:
            raise ValueError(f"CLOUDFLARE_DAILY_NEURON_BUDGET must be between 1 and {FREE_DAILY_NEURONS}.")
        self.path = path
        self.limit = limit
        self._lock = threading.Lock()

    @staticmethod
    def _today() -> str:
        return datetime.now(timezone.utc).date().isoformat()

    def reserve(self, input_bytes: int) -> int:
        # UTF-8 bytes are a conservative token upper estimate for ordinary text.
        neurons = max(1, math.ceil(input_bytes * NEURONS_PER_MILLION_TOKENS / 1_000_000))
        with self._lock:
            today = self._today()
            try:
                state = json.loads(self.path.read_text(encoding="utf-8"))
            except FileNotFoundError:
                used = 0
            except (OSError, ValueError, TypeError) as error:
                raise EmbeddingBudgetExceeded(
                    "Cloudflare daily usage counter cannot be read; refusing embeddings to protect the free-tier limit."
                ) from error
            else:
                try:
                    used = int(state["neurons"]) if state["date_utc"] == today else 0
                    if used < 0:
                        raise ValueError("negative counter")
                except (KeyError, TypeError, ValueError) as error:
                    raise EmbeddingBudgetExceeded(
                        "Cloudflare daily usage counter is invalid; refusing embeddings to protect the free-tier limit."
                    ) from error
            if used + neurons > self.limit:
                raise EmbeddingBudgetExceeded(
                    f"Cloudflare embedding daily budget reached ({used}/{self.limit} estimated Neurons UTC). "
                    "Try again after the daily reset or lower document/query volume."
                )
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_name(f"{self.path.name}.{uuid4().hex}.tmp")
            temp.write_text(json.dumps({"date_utc": today, "neurons": used + neurons}), encoding="utf-8")
            temp.replace(self.path)
            return neurons


# All strategy calls in one API process share this lock and counter. The UI
# invokes vector and hybrid retrieval concurrently, so per-client locks race
# when they atomically replace the same Windows file.
embedding_budget = DailyNeuronBudget(
    settings.embedding_storage_dir / "cloudflare-daily-usage.json",
    settings.cloudflare_daily_neuron_budget,
)


class CloudflareEmbeddingModel:
    """Cloudflare Workers AI embeddings with a hard local daily spend ceiling."""

    def __init__(self):
        if not settings.cloudflare_embedding_account_id or not settings.cloudflare_embedding_api_token:
            raise EmbeddingProviderError(
                "Cloudflare embeddings need CLOUDFLARE_EMBEDDING_ACCOUNT_ID and CLOUDFLARE_EMBEDDING_API_TOKEN configured."
            )
        self.model_name = settings.cloudflare_embedding_model
        self.url = (
            "https://api.cloudflare.com/client/v4/accounts/"
            f"{settings.cloudflare_embedding_account_id}/ai/run/{self.model_name}"
        )
        self.budget = embedding_budget

    @staticmethod
    def _split_utf8(text: str) -> list[str]:
        parts: list[str] = []
        current: list[str] = []
        size = 0
        for char in text:
            char_size = len(char.encode("utf-8"))
            if current and size + char_size > MAX_MODEL_INPUT_BYTES:
                parts.append("".join(current))
                current, size = [], 0
            current.append(char)
            size += char_size
        if current:
            parts.append("".join(current))
        return parts or [" "]

    @staticmethod
    def _extract_vectors(payload: dict) -> list[list[float]]:
        result = payload.get("result", {})
        if isinstance(result, dict):
            data = result.get("data")
            if isinstance(data, list) and data and isinstance(data[0], dict):
                vectors = [item.get("embedding") for item in data]
            elif isinstance(data, list):
                vectors = data
            else:
                vectors = result.get("embeddings")
        else:
            vectors = result
        if not isinstance(vectors, list) or not all(isinstance(row, list) for row in vectors):
            raise EmbeddingProviderError("Cloudflare returned an unexpected embeddings payload.")
        try:
            normalized = [[float(value) for value in row] for row in vectors]
        except (TypeError, ValueError) as error:
            raise EmbeddingProviderError("Cloudflare returned non-numeric embedding values.") from error
        if any(not row for row in normalized) or (normalized and len({len(row) for row in normalized}) != 1):
            raise EmbeddingProviderError("Cloudflare returned embeddings with inconsistent dimensions.")
        return normalized

    def encode(self, texts: list[str], **_kwargs) -> np.ndarray:
        if not texts:
            return np.empty((0, 384), dtype=np.float32)
        pieces_by_text = [self._split_utf8(text) for text in texts]
        flat_pieces = [piece for pieces in pieces_by_text for piece in pieces]
        vectors: list[list[float]] = []
        for start in range(0, len(flat_pieces), MAX_BATCH_ITEMS):
            batch = flat_pieces[start:start + MAX_BATCH_ITEMS]
            self.budget.reserve(sum(len(item.encode("utf-8")) for item in batch))
            try:
                response = httpx.post(
                    self.url,
                    headers={"Authorization": f"Bearer {settings.cloudflare_embedding_api_token}"},
                    json={"text": batch},
                    timeout=60.0,
                )
                response.raise_for_status()
                payload = response.json()
                batch_vectors = self._extract_vectors(payload)
            except EmbeddingProviderError:
                raise
            except (httpx.HTTPError, ValueError, TypeError) as error:
                raise EmbeddingProviderError("Cloudflare embedding request failed.") from error
            if len(batch_vectors) != len(batch):
                raise EmbeddingProviderError("Cloudflare returned a different number of embeddings than inputs.")
            vectors.extend(batch_vectors)

        cursor = 0
        rows = []
        for pieces in pieces_by_text:
            merged = np.mean(np.asarray(vectors[cursor:cursor + len(pieces)], dtype=np.float32), axis=0)
            norm = float(np.linalg.norm(merged))
            rows.append(merged / norm if norm else merged)
            cursor += len(pieces)
        return np.asarray(rows, dtype=np.float32)
