from fastapi import APIRouter, HTTPException, Request

from app.schemas.retrieval import RetrievalRequest, RetrievalResponse
from app.services.retrieval import run_retrieval
from app.services.embedding_provider import EmbeddingBudgetExceeded, EmbeddingProviderError

router = APIRouter()


@router.post("/search", response_model=RetrievalResponse)
def search_documents(payload: RetrievalRequest, request: Request) -> RetrievalResponse:
    try:
        return run_retrieval(payload, workspace_id=request.state.workspace_id)
    except EmbeddingBudgetExceeded as error:
        raise HTTPException(status_code=429, detail=str(error)) from error
    except EmbeddingProviderError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
