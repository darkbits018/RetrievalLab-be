"""Signed, anonymous workspace sessions and scoped storage paths."""

import base64
import hashlib
import hmac
import json
import secrets
import shutil
import threading
import time
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException, Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import settings


COOKIE_NAME = "retrieval_lab_session"
_DEV_SECRET = secrets.token_urlsafe(32).encode("ascii")
_MAINTENANCE_LOCK = threading.Lock()
_LAST_MAINTENANCE = 0.0


def _secret() -> bytes:
    if settings.session_secret:
        secret = settings.session_secret.encode("utf-8")
        if settings.environment.lower() == "production" and len(secret) < 32:
            raise RuntimeError("SESSION_SECRET must contain at least 32 bytes in production.")
        if settings.environment.lower() == "production" and not settings.session_cookie_secure:
            raise RuntimeError("SESSION_COOKIE_SECURE=true is required in production.")
        return secret
    if settings.environment.lower() == "production":
        raise RuntimeError("SESSION_SECRET must be configured in production.")
    return _DEV_SECRET


if settings.environment.lower() == "production":
    if not settings.allowed_hosts or "*" in settings.allowed_hosts:
        raise RuntimeError("Set ALLOWED_HOSTS to explicit production hostnames.")
    if not settings.cors_origins or "*" in settings.cors_origins:
        raise RuntimeError("Set CORS_ORIGINS to explicit frontend origins in production.")


def _sign(payload: dict) -> str:
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    encoded = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    signature = hmac.new(_secret(), encoded.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{encoded}.{signature}"


def _verify(value: str | None) -> dict | None:
    if not value or "." not in value:
        return None
    encoded, supplied = value.rsplit(".", 1)
    expected = hmac.new(_secret(), encoded.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(supplied, expected):
        return None
    try:
        payload = json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))
        if payload.get("exp", 0) <= int(time.time()):
            return None
        # Anonymous workspaces use random UUIDs; this rejects path traversal even
        # if a future change accidentally widens the token payload.
        payload["workspace_id"] = str(UUID(payload["workspace_id"]))
        if not isinstance(payload.get("authenticated", False), bool):
            return None
        return payload
    except (ValueError, TypeError, AttributeError):
        return None


def csrf_token(workspace_id: str) -> str:
    return hmac.new(_secret(), f"csrf:{workspace_id}".encode("utf-8"), hashlib.sha256).hexdigest()


def scoped_root(base: Path, workspace_id: str) -> Path:
    return base / workspace_id


def maintain_workspaces(workspace_id: str) -> None:
    """Touch this workspace and remove anonymous workspace data after TTL."""
    global _LAST_MAINTENANCE
    now = time.monotonic()
    roots = (settings.storage_dir, settings.evaluation_storage_dir, settings.embedding_storage_dir)
    for root in roots:
        current = scoped_root(root, workspace_id)
        current.mkdir(parents=True, exist_ok=True)
        current.touch()
    if now - _LAST_MAINTENANCE < 900 or not _MAINTENANCE_LOCK.acquire(blocking=False):
        return
    try:
        cutoff = time.time() - max(1, settings.anonymous_workspace_ttl_hours) * 3600
        for root in roots:
            if not root.exists():
                continue
            for folder in root.iterdir():
                if not folder.is_dir() or folder.name == workspace_id:
                    continue
                try:
                    if not (folder / ".persistent").exists() and folder.stat().st_mtime < cutoff:
                        shutil.rmtree(folder)
                except FileNotFoundError:
                    pass
        _LAST_MAINTENANCE = now
    finally:
        _MAINTENANCE_LOCK.release()


class WorkspaceSessionMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        session = _verify(request.cookies.get(COOKIE_NAME))
        if session is None:
            session = {
                "workspace_id": str(uuid4()),
                "authenticated": False,
                "exp": int(time.time()) + max(1, settings.anonymous_workspace_ttl_hours) * 3600,
            }
        workspace_id = session["workspace_id"]
        maintain_workspaces(workspace_id)
        request.state.workspace_id = workspace_id
        request.state.authenticated = bool(session.get("authenticated", False))
        request.state.workspace_session = session
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            supplied = request.headers.get("x-csrf-token", "")
            if not hmac.compare_digest(supplied, csrf_token(workspace_id)):
                return JSONResponse({"detail": "Session verification failed. Refresh and retry."}, status_code=403)

        response = await call_next(request)
        # Refresh the signed session expiry on activity.
        session = request.state.workspace_session
        session["exp"] = int(time.time()) + max(1, settings.anonymous_workspace_ttl_hours) * 3600
        response.set_cookie(
            COOKIE_NAME,
            _sign(session),
            max_age=max(1, settings.anonymous_workspace_ttl_hours) * 3600,
            httponly=True,
            secure=settings.session_cookie_secure,
            samesite="lax",
            path="/",
        )
        return response


def session_response(request: Request) -> dict:
    return {
        "authenticated": bool(request.state.authenticated),
        "csrf_token": csrf_token(request.state.workspace_id),
        "workspace_expires_in_hours": None if request.state.authenticated else settings.anonymous_workspace_ttl_hours,
        "sign_in_available": all((settings.auth_oidc_issuer, settings.auth_oidc_client_id,
                                   settings.auth_oidc_client_secret, settings.auth_oidc_redirect_uri,
                                   settings.public_app_url)),
    }


def promote_workspace(source_workspace_id: str, user_workspace_id: str) -> None:
    """Move guest data into its stable account workspace and mark it persistent."""
    for root in (settings.storage_dir, settings.evaluation_storage_dir, settings.embedding_storage_dir):
        source = scoped_root(root, source_workspace_id)
        target = scoped_root(root, user_workspace_id)
        target.mkdir(parents=True, exist_ok=True)
        if source.resolve() != target.resolve() and source.exists():
            for item in source.iterdir():
                if item.name == ".persistent":
                    continue
                destination = target / item.name
                if destination.exists():
                    raise RuntimeError("Could not safely merge the temporary workspace.")
                shutil.move(str(item), str(destination))
            shutil.rmtree(source)
        (target / ".persistent").touch()
