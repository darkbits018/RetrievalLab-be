from pydantic import BaseModel, Field


class RelevantPassage(BaseModel):
    """Character span in a stored document's extracted text."""

    document_id: str
    start_char: int = Field(ge=0)
    end_char: int = Field(gt=0)


class BenchmarkCase(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    query: str = Field(min_length=1, max_length=2000)
    relevant_passages: list[RelevantPassage] = Field(min_length=1)


class EvaluationRequest(BaseModel):
    cases: list[BenchmarkCase] = Field(min_length=1, max_length=500)
    strategies: list[str] = Field(default_factory=lambda: ["keyword", "vector", "hybrid"], min_length=1)
    cutoffs: list[int] = Field(default_factory=lambda: [1, 3, 5], min_length=1)


class QueryEvaluation(BaseModel):
    case_id: str
    query: str
    relevant_chunk_count: int
    retrieved_chunk_ids: list[str]
    latency_ms: float
    recall_at_k: dict[str, float]
    precision_at_k: dict[str, float]
    reciprocal_rank: float
    ndcg_at_k: dict[str, float]


class StrategyEvaluation(BaseModel):
    strategy: str
    query_count: int
    latency_ms_mean: float
    recall_at_k: dict[str, float]
    precision_at_k: dict[str, float]
    mrr: float
    ndcg_at_k: dict[str, float]
    queries: list[QueryEvaluation]


class EvaluationResponse(BaseModel):
    case_count: int
    cutoffs: list[int]
    results: list[StrategyEvaluation]
