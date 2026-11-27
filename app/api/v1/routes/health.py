from fastapi import APIRouter, Request

from app.core.config import settings

router = APIRouter()


@router.get("/session")
def get_session(request: Request) -> dict:
    from app.services.workspace_session import session_response

    return session_response(request)


@router.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
    }
