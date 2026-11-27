from fastapi import APIRouter, HTTPException

from app.schemas.evaluation import EvaluationRequest, EvaluationResponse
from app.services.evaluation import run_evaluation

router = APIRouter()


@router.post("/run", response_model=EvaluationResponse)
def evaluate_retrievers(request: EvaluationRequest) -> EvaluationResponse:
    try:
        return run_evaluation(request)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
