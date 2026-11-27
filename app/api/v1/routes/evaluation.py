from fastapi import APIRouter, HTTPException, Request

from app.schemas.evaluation import (
    BenchmarkCreate,
    BenchmarkDataset,
    EvaluationRequest,
    EvaluationResponse,
    EvaluationRun,
    EvaluationRunList,
)
from app.services.evaluation import run_evaluation, validate_evaluation_request
from app.services.evaluation_store import get_evaluation_store
from app.services.embedding_provider import EmbeddingBudgetExceeded, EmbeddingProviderError

router = APIRouter()


@router.post("/run", response_model=EvaluationResponse)
def evaluate_retrievers(payload: EvaluationRequest, request: Request) -> EvaluationResponse:
    try:
        response = run_evaluation(payload, workspace_id=request.state.workspace_id)
        return get_evaluation_store(request.state.workspace_id).save_run(payload, response).result
    except EmbeddingBudgetExceeded as error:
        raise HTTPException(status_code=429, detail=str(error)) from error
    except EmbeddingProviderError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/benchmarks", response_model=BenchmarkDataset, status_code=201)
def create_benchmark(payload: BenchmarkCreate, request: Request) -> BenchmarkDataset:
    try:
        validate_evaluation_request(
            EvaluationRequest(cases=payload.cases, strategies=payload.strategies, cutoffs=payload.cutoffs),
            request.state.workspace_id,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return get_evaluation_store(request.state.workspace_id).create_benchmark(payload)


@router.get("/benchmarks", response_model=list[BenchmarkDataset])
def list_benchmarks(request: Request) -> list[BenchmarkDataset]:
    return get_evaluation_store(request.state.workspace_id).list_benchmarks()


@router.get("/benchmarks/{benchmark_id}", response_model=BenchmarkDataset)
def get_benchmark(benchmark_id: str, request: Request) -> BenchmarkDataset:
    benchmark = get_evaluation_store(request.state.workspace_id).get_benchmark(benchmark_id)
    if benchmark is None:
        raise HTTPException(status_code=404, detail="Benchmark not found.")
    return benchmark


@router.post("/benchmarks/{benchmark_id}/run", response_model=EvaluationResponse)
def run_saved_benchmark(benchmark_id: str, request: Request) -> EvaluationResponse:
    store = get_evaluation_store(request.state.workspace_id)
    benchmark = store.get_benchmark(benchmark_id)
    if benchmark is None:
        raise HTTPException(status_code=404, detail="Benchmark not found.")
    evaluation_request = EvaluationRequest(cases=benchmark.cases, strategies=benchmark.strategies, cutoffs=benchmark.cutoffs)
    try:
        result = run_evaluation(evaluation_request, workspace_id=request.state.workspace_id)
    except EmbeddingBudgetExceeded as error:
        raise HTTPException(status_code=429, detail=str(error)) from error
    except EmbeddingProviderError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return store.save_run(evaluation_request, result, benchmark_id).result


@router.get("/runs", response_model=EvaluationRunList)
def list_evaluation_runs(request: Request, limit: int = 100) -> EvaluationRunList:
    if limit < 1 or limit > 500:
        raise HTTPException(status_code=422, detail="Limit must be between 1 and 500.")
    store = get_evaluation_store(request.state.workspace_id)
    return EvaluationRunList(items=store.list_runs(limit), total=store.count_runs())


@router.get("/runs/{run_id}", response_model=EvaluationRun)
def get_evaluation_run(run_id: str, request: Request) -> EvaluationRun:
    run = get_evaluation_store(request.state.workspace_id).get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found.")
    return run
