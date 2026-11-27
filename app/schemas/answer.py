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
    source_pages: list[int] = Field(default_factory=list)


class FaithfulnessClaim(BaseModel):
    claim: str
    supported: bool
    explanation: str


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
    faithfulness_score: float | None = None
    faithfulness_judge_model: str | None = None
    faithfulness_judge_latency_ms: float | None = None
    faithfulness_claims: list[FaithfulnessClaim] = Field(default_factory=list)
