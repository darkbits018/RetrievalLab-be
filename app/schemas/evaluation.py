from datetime import datetime

from pydantic import BaseModel, Field, model_validator


class RelevantPassage(BaseModel):
    """Character span in a stored document's extracted text."""

    document_id: str
    start_char: int = Field(ge=0)
    end_char: int = Field(gt=0)

    @model_validator(mode="after")
    def validate_order(self):
        if self.start_char >= self.end_char:
            raise ValueError("end_char must be greater than start_char")
        return self


class BenchmarkCase(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    query: str = Field(min_length=1, max_length=2000)
    relevant_passages: list[RelevantPassage] = Field(min_length=1)


class EvaluationRequest(BaseModel):
    cases: list[BenchmarkCase] = Field(min_length=1, max_length=500)
    strategies: list[str] = Field(default_factory=lambda: ["keyword", "vector", "hybrid"], min_length=1)
    cutoffs: list[int] = Field(default_factory=lambda: [1, 3, 5], min_length=1)

    @model_validator(mode="after")
    def validate_unique_cases(self):
        case_ids = [case.id for case in self.cases]
        if len(case_ids) != len(set(case_ids)):
            raise ValueError("Benchmark case IDs must be unique")
        return self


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
    run_id: str | None = None
    benchmark_id: str | None = None
    created_at: datetime | None = None
    case_count: int
    cutoffs: list[int]
    results: list[StrategyEvaluation]


class BenchmarkCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    cases: list[BenchmarkCase] = Field(min_length=1, max_length=500)
    strategies: list[str] = Field(default_factory=lambda: ["keyword", "vector", "hybrid"], min_length=1)
    cutoffs: list[int] = Field(default_factory=lambda: [1, 3, 5], min_length=1)

    @model_validator(mode="after")
    def validate_unique_cases(self):
        case_ids = [case.id for case in self.cases]
        if len(case_ids) != len(set(case_ids)):
            raise ValueError("Benchmark case IDs must be unique")
        return self


class BenchmarkDataset(BenchmarkCreate):
    id: str
    created_at: datetime


class EvaluationRun(BaseModel):
    id: str
    benchmark_id: str | None = None
    created_at: datetime
    request: EvaluationRequest
    result: EvaluationResponse


class EvaluationRunList(BaseModel):
    items: list[EvaluationRun]
    total: int
