from uuid import NAMESPACE_URL, uuid4, uuid5

from fastapi import APIRouter, HTTPException, Request
from starlette.responses import RedirectResponse

from app.core.config import settings
from app.services.workspace_session import promote_workspace

router = APIRouter()


def oidc_client():
    try:
        from authlib.integrations.starlette_client import OAuth
    except ImportError as error:
        raise HTTPException(status_code=503, detail="Install backend requirements to enable sign-in.") from error
    values = (
        settings.auth_oidc_issuer,
        settings.auth_oidc_client_id,
        settings.auth_oidc_client_secret,
        settings.auth_oidc_redirect_uri,
        settings.public_app_url,
    )
    if not all(values):
        raise HTTPException(status_code=503, detail="Sign-in has not been configured for this deployment.")
    oauth = OAuth()
    oauth.register(
        name="retrieval_lab_oidc",
        server_metadata_url=f"{settings.auth_oidc_issuer}/.well-known/openid-configuration",
        client_id=settings.auth_oidc_client_id,
        client_secret=settings.auth_oidc_client_secret,
        client_kwargs={"scope": "openid profile email"},
    )
    return oauth.retrieval_lab_oidc


@router.get("/login")
async def login(request: Request):
    client = oidc_client()
    request.session.clear()
    return await client.authorize_redirect(request, settings.auth_oidc_redirect_uri)


@router.get("/callback")
async def callback(request: Request):
    client = oidc_client()
    try:
        token = await client.authorize_access_token(request)
        claims = token.get("userinfo")
        if not claims or not claims.get("sub"):
            claims = await client.userinfo(token=token)
        subject = claims.get("sub") if claims else None
        if not subject:
            raise ValueError("Identity provider returned no stable subject.")
        account_workspace_id = str(uuid5(NAMESPACE_URL, f"{settings.auth_oidc_issuer}|{subject}"))
        promote_workspace(request.state.workspace_id, account_workspace_id)
    except Exception as error:
        request.session.clear()
        raise HTTPException(status_code=401, detail="Sign-in could not be verified. Please retry.") from error

    request.state.workspace_id = account_workspace_id
    request.state.authenticated = True
    request.state.workspace_session = {
        "workspace_id": account_workspace_id,
        "authenticated": True,
        "exp": 0,
    }
    request.session.clear()
    return RedirectResponse(settings.public_app_url.rstrip("/"), status_code=303)


@router.post("/logout")
def logout(request: Request):
    if not request.state.authenticated:
        raise HTTPException(status_code=401, detail="You are not signed in.")
    request.state.workspace_id = str(uuid4())
    request.state.authenticated = False
    request.state.workspace_session = {
        "workspace_id": request.state.workspace_id,
        "authenticated": False,
        "exp": 0,
    }
    return {"authenticated": False}
