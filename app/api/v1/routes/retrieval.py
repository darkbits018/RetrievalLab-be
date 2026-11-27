from fastapi import APIRouter, HTTPException

from app.schemas.retrieval import RetrievalRequest, RetrievalResponse
from app.services.retrieval import run_retrieval

router = APIRouter()


@router.post("/search", response_model=RetrievalResponse)
def search_documents(request: RetrievalRequest) -> RetrievalResponse:
    try:
        return run_retrieval(request)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
