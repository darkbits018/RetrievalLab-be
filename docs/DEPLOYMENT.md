# Deployment notes

## Local development

The local frontend may call `http://localhost:8000/api/v1` directly. For deployment, use a same-origin path such as `/api/v1` that the frontend host proxies to the private backend service. Do not expose the backend port publicly just to make browser requests work.

## OpenID Connect save flow

Create an OIDC client with the callback URL that is reachable through the proxy, for example `https://your-app.example/api/v1/auth/callback`. Set these backend secrets/settings:

```dotenv
SESSION_SECRET=<long random secret>
SESSION_COOKIE_SECURE=true
APP_ENV=production
ALLOWED_HOSTS=your-app.example
CORS_ORIGINS=https://your-app.example
AUTH_OIDC_ISSUER=https://your-identity-provider.example
AUTH_OIDC_CLIENT_ID=<client id>
AUTH_OIDC_CLIENT_SECRET=<secret>
AUTH_OIDC_REDIRECT_URI=https://your-app.example/api/v1/auth/callback
PUBLIC_APP_URL=https://your-app.example
```

The frontend exposes “Sign in to save” only when OIDC is configured. The identity provider must support standard OpenID Connect discovery at `/.well-known/openid-configuration`. The provider's stable `sub` claim and issuer identify the account; email is not used as the storage key. Keep the callback and app URLs on HTTPS in production.

## Reverse proxy contract

The public frontend origin should forward `/api/v1/*` to the backend over a private network. Forward the original `Host` (or configure trusted host validation), cookies in both directions, and `X-CSRF-Token`. Avoid caching all API responses, especially document and session endpoints. Enforce body limits consistent with `MAX_UPLOAD_BYTES`, request timeouts that account for OCR and model calls, and rate limits for upload, retrieval, answer, and evaluation routes.

The project does not ship a provider-specific proxy config because the frontend/backend host has not been selected. The backend can remain firewall-private; the proxy is the public entry point and must apply its own edge controls.
