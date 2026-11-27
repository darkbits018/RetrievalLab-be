from pydantic import BaseModel, Field


class AnswerRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    document_ids: list[str] | None = None
    strategy: str = "hybrid"
    top_k: int = Field(default=5, ge=1, le=20)


class Citation(BaseModel):
    document_id: str
    filename: str
    chunk_index: int
    quote: str
    verified: bool


class AnswerResponse(BaseModel):
    query: str
    answer: str
    strategy: str
    model: str
    citations: list[Citation]
    citation_precision: float
    evidence_coverage: float
    retrieval_latency_ms: float
    generation_latency_ms: float
    input_tokens: int | None = None
    output_tokens: int | None = None
