from fastapi import APIRouter

from app.api.v1.routes.health import router as health_router
from app.api.v1.routes.documents import router as documents_router
from app.api.v1.routes.retrieval import router as retrieval_router
from app.api.v1.routes.evaluation import router as evaluation_router
from app.api.v1.routes.answers import router as answers_router
from app.api.v1.routes.auth import router as auth_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["health"])
api_router.include_router(documents_router, prefix="/documents", tags=["documents"])
api_router.include_router(retrieval_router, prefix="/retrieval", tags=["retrieval"])
api_router.include_router(evaluation_router, prefix="/evaluation", tags=["evaluation"])
api_router.include_router(answers_router, prefix="/answers", tags=["answers"])
api_router.include_router(auth_router, prefix="/auth", tags=["authentication"])
