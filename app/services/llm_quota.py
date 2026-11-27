"""Daily Cloudflare Workers AI budget guard for chat completions."""

import json
import math
import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

from app.core.config import settings


FREE_DAILY_NEURONS = 10_000
NEURONS_PER_MILLION_TOKENS = {
    "@cf/google/gemma-4-26b-a4b-it": (9_091, 27_273),
    "@cf/qwen/qwen3.8-27b": (40_909, 290_909),
}


class CloudflareLLMQuota:
    """Reserve conservative input/output Neuron estimates before each chat request."""

    def __init__(self, path: Path, limit: int):
        if limit < 1 or limit > FREE_DAILY_NEURONS:
            raise ValueError(f"CLOUDFLARE_LLM_DAILY_NEURON_BUDGET must be between 1 and {FREE_DAILY_NEURONS}.")
        self.path = path
        self.limit = limit
        self._lock = threading.Lock()

    @staticmethod
    def _today() -> str:
        return datetime.now(timezone.utc).date().isoformat()

    def reserve(self, messages: list[dict], model: str, max_output_tokens: int) -> int:
        rates = NEURONS_PER_MILLION_TOKENS.get(model)
        if rates is None:
            raise HTTPException(
                status_code=422,
                detail=(f"No free-tier quota profile is configured for Cloudflare model '{model}'. "
                        "Use @cf/google/gemma-4-26b-a4b-it or @cf/qwen/qwen3.8-27b."),
            )
        if max_output_tokens < 1 or max_output_tokens > 4096:
            raise HTTPException(status_code=422, detail="LLM_MAX_OUTPUT_TOKENS must be between 1 and 4096.")
        input_bytes = sum(
            len(str(message.get("content", "")).encode("utf-8"))
            for message in messages
        )
        input_rate, output_rate = rates
        estimated = max(1, math.ceil(input_bytes * input_rate / 1_000_000))
        estimated += max(1, math.ceil(max_output_tokens * output_rate / 1_000_000))

        with self._lock:
            today = self._today()
            try:
                state = json.loads(self.path.read_text(encoding="utf-8"))
            except FileNotFoundError:
                used = 0
            except (OSError, ValueError, TypeError) as error:
                raise HTTPException(
                    status_code=503,
                    detail="Cloudflare LLM usage counter is unreadable; refusing the call to protect the free quota.",
                ) from error
            else:
                try:
                    used = int(state["neurons"]) if state["date_utc"] == today else 0
                    if used < 0:
                        raise ValueError("negative counter")
                except (KeyError, TypeError, ValueError) as error:
                    raise HTTPException(
                        status_code=503,
                        detail="Cloudflare LLM usage counter is invalid; refusing the call to protect the free quota.",
                    ) from error

            if used + estimated > self.limit:
                raise HTTPException(
                    status_code=429,
                    detail=(f"Cloudflare LLM daily budget reached ({used}/{self.limit} estimated Neurons UTC). "
                            "It resets at 00:00 UTC."),
                )
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_name(f"{self.path.name}.{uuid4().hex}.tmp")
            temp.write_text(json.dumps({"date_utc": today, "neurons": used + estimated}), encoding="utf-8")
            temp.replace(self.path)
        return estimated


llm_quota = CloudflareLLMQuota(
    settings.embedding_storage_dir / "cloudflare-llm-daily-usage.json",
    settings.cloudflare_llm_daily_neuron_budget,
)


def reserve_cloudflare_llm(messages: list[dict], model: str) -> None:
    if "api.cloudflare.com/client/v4/accounts/" not in settings.llm_base_url:
        return
    expected_path = f"/accounts/{settings.cloudflare_llm_account_id}/ai/v1"
    if not settings.cloudflare_llm_account_id or expected_path not in settings.llm_base_url:
        raise HTTPException(
            status_code=503,
            detail="Cloudflare LLM URL must use CLOUDFLARE_LLM_ACCOUNT_ID so its free-tier budget can be enforced.",
        )
    if not settings.cloudflare_llm_api_token:
        raise HTTPException(status_code=503, detail="CLOUDFLARE_LLM_API_TOKEN is required for the Cloudflare LLM account.")
    llm_quota.reserve(messages, model, settings.llm_max_output_tokens)
