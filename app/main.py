from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.middleware.sessions import SessionMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.services.workspace_session import WorkspaceSessionMiddleware, _secret

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Document ingestion, retrieval, and evaluation APIs.",
)
app.include_router(api_router, prefix="/api/v1")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.allowed_hosts))
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)
app.add_middleware(WorkspaceSessionMiddleware)
app.add_middleware(
    SessionMiddleware,
    secret_key=_secret().decode("utf-8"),
    same_site="lax",
    https_only=settings.session_cookie_secure,
    session_cookie="retrieval_lab_oauth",
    max_age=600,
)


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {"name": settings.app_name, "docs": "/docs", "health": "/api/v1/health"}
