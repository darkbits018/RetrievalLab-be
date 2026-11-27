import json
import re
from time import perf_counter

import httpx
from fastapi import HTTPException

from app.core.config import settings
from app.schemas.answer import AnswerRequest, AnswerResponse, Citation
from app.schemas.retrieval import EvidenceChunk, RetrievalRequest
from app.services.retrieval import run_retrieval


def _parse_json_object(content: str) -> dict:
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE)
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError as error:
        raise HTTPException(status_code=502, detail="Model did not return valid JSON.") from error
    if not isinstance(value, dict) or not isinstance(value.get("answer"), str):
        raise HTTPException(status_code=502, detail="Model response must contain an answer string.")
    if not isinstance(value.get("citations", []), list):
        raise HTTPException(status_code=502, detail="Model citations must be a list.")
    return value


def _validate_citations(raw_citations: list, evidence: list[EvidenceChunk]) -> list[Citation]:
    evidence_by_id = {(item.document_id, item.chunk_index): item for item in evidence}
    citations: list[Citation] = []
    for raw in raw_citations:
        if not isinstance(raw, dict):
            continue
        try:
            key = (str(raw["document_id"]), int(raw["chunk_index"]))
            quote = str(raw["quote"]).strip()
        except (KeyError, TypeError, ValueError):
            continue
        item = evidence_by_id.get(key)
        if not quote:
            continue
        citations.append(Citation(
            document_id=key[0],
            filename=item.filename if item else "unknown",
            chunk_index=key[1],
            quote=quote,
            verified=bool(item and quote.casefold() in item.text.casefold()),
        ))
    return citations


async def answer_question(request: AnswerRequest) -> AnswerResponse:
    if not settings.llm_base_url or not settings.llm_model:
        raise HTTPException(
            status_code=503,
            detail="Answer generation is not configured. Set LLM_BASE_URL and LLM_MODEL (and LLM_API_KEY if required).",
        )

    retrieval_started = perf_counter()
    try:
        retrieval = run_retrieval(RetrievalRequest(
            query=request.query,
            document_ids=request.document_ids,
            top_k=request.top_k,
            strategy=request.strategy,
        ))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    retrieval_latency = (perf_counter() - retrieval_started) * 1000
    if not retrieval.results:
        return AnswerResponse(
            query=request.query,
            answer="I couldn't find relevant evidence in the selected documents.",
            strategy=request.strategy,
            model=settings.llm_model,
            citations=[],
            citation_precision=0.0,
            evidence_coverage=0.0,
            retrieval_latency_ms=round(retrieval_latency, 3),
            generation_latency_ms=0.0,
        )

    evidence_payload = [
        {
            "document_id": item.document_id,
            "filename": item.filename,
            "chunk_index": item.chunk_index,
            "section_path": item.section_path,
            "text": item.text,
        }
        for item in retrieval.results
    ]
    messages = [
        {
            "role": "system",
            "content": (
                "Answer only from the supplied evidence. If it is insufficient, say so. "
                "Return only JSON with keys answer and citations. Each citation must be "
                "an object with document_id, chunk_index, and an exact quote copied from "
                "that evidence. Do not cite evidence IDs that were not supplied."
            ),
        },
        {
            "role": "user",
            "content": json.dumps({"question": request.query, "evidence": evidence_payload}),
        },
    ]
    headers = {"Content-Type": "application/json"}
    if settings.llm_api_key:
        headers["Authorization"] = f"Bearer {settings.llm_api_key}"
    started = perf_counter()
    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            response = await client.post(
                f"{settings.llm_base_url}/chat/completions",
                headers=headers,
                json={"model": settings.llm_model, "messages": messages, "temperature": 0},
            )
            response.raise_for_status()
    except httpx.HTTPStatusError as error:
        raise HTTPException(status_code=502, detail=f"Generation provider returned HTTP {error.response.status_code}.") from error
    except httpx.HTTPError as error:
        raise HTTPException(status_code=502, detail="Could not reach the generation provider.") from error
    generation_latency = (perf_counter() - started) * 1000
    try:
        provider_payload = response.json()
        content = provider_payload["choices"][0]["message"]["content"]
        usage = provider_payload.get("usage", {})
    except (ValueError, KeyError, IndexError, TypeError) as error:
        raise HTTPException(status_code=502, detail="Generation provider returned an unexpected response.") from error
    if not isinstance(content, str):
        raise HTTPException(status_code=502, detail="Generation provider returned an empty message.")
    output = _parse_json_object(content)
    citations = _validate_citations(output.get("citations", []), retrieval.results)
    verified_count = sum(citation.verified for citation in citations)
    precision = verified_count / len(citations) if citations else 0.0
    evidence_coverage = len({(c.document_id, c.chunk_index) for c in citations if c.verified}) / len(retrieval.results)
    return AnswerResponse(
        query=request.query,
        answer=output["answer"],
        strategy=request.strategy,
        model=settings.llm_model,
        citations=citations,
        citation_precision=round(precision, 4),
        evidence_coverage=round(evidence_coverage, 4),
        retrieval_latency_ms=round(retrieval_latency, 3),
        generation_latency_ms=round(generation_latency, 3),
        input_tokens=usage.get("prompt_tokens"),
        output_tokens=usage.get("completion_tokens"),
    )
