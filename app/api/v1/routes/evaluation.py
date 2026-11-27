from fastapi import APIRouter, HTTPException

from app.schemas.evaluation import (
    BenchmarkCreate,
    BenchmarkDataset,
    EvaluationRequest,
    EvaluationResponse,
    EvaluationRun,
    EvaluationRunList,
)
from app.services.evaluation import run_evaluation, validate_evaluation_request
from app.services.evaluation_store import evaluation_store

router = APIRouter()


@router.post("/run", response_model=EvaluationResponse)
def evaluate_retrievers(request: EvaluationRequest) -> EvaluationResponse:
    try:
        response = run_evaluation(request)
        return evaluation_store.save_run(request, response).result
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/benchmarks", response_model=BenchmarkDataset, status_code=201)
def create_benchmark(payload: BenchmarkCreate) -> BenchmarkDataset:
    try:
        validate_evaluation_request(EvaluationRequest(cases=payload.cases, strategies=payload.strategies, cutoffs=payload.cutoffs))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return evaluation_store.create_benchmark(payload)


@router.get("/benchmarks", response_model=list[BenchmarkDataset])
def list_benchmarks() -> list[BenchmarkDataset]:
    return evaluation_store.list_benchmarks()


@router.get("/benchmarks/{benchmark_id}", response_model=BenchmarkDataset)
def get_benchmark(benchmark_id: str) -> BenchmarkDataset:
    benchmark = evaluation_store.get_benchmark(benchmark_id)
    if benchmark is None:
        raise HTTPException(status_code=404, detail="Benchmark not found.")
    return benchmark


@router.post("/benchmarks/{benchmark_id}/run", response_model=EvaluationResponse)
def run_saved_benchmark(benchmark_id: str) -> EvaluationResponse:
    benchmark = evaluation_store.get_benchmark(benchmark_id)
    if benchmark is None:
        raise HTTPException(status_code=404, detail="Benchmark not found.")
    request = EvaluationRequest(cases=benchmark.cases, strategies=benchmark.strategies, cutoffs=benchmark.cutoffs)
    try:
        result = run_evaluation(request)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return evaluation_store.save_run(request, result, benchmark_id).result


@router.get("/runs", response_model=EvaluationRunList)
def list_evaluation_runs(limit: int = 100) -> EvaluationRunList:
    if limit < 1 or limit > 500:
        raise HTTPException(status_code=422, detail="Limit must be between 1 and 500.")
    return EvaluationRunList(items=evaluation_store.list_runs(limit), total=evaluation_store.count_runs())


@router.get("/runs/{run_id}", response_model=EvaluationRun)
def get_evaluation_run(run_id: str) -> EvaluationRun:
    run = evaluation_store.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found.")
    return run
