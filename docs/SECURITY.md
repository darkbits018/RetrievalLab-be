# Security and privacy model

## Workspaces

- Every browser receives a random workspace ID in a signed, `HttpOnly`, `SameSite=Lax` cookie. API clients cannot choose a workspace ID, and each document, embedding cache, benchmark, and run is stored under that workspace.
- Mutating API requests require a CSRF token obtained from `GET /api/v1/session`. The frontend sends it in `X-CSRF-Token`; browser cookies are sent with credentials.
- Guest workspace data is removed after `ANONYMOUS_WORKSPACE_TTL_HOURS` of inactivity (24 hours by default). The browser displays this retention window. Cleanup runs opportunistically at most every 15 minutes; it is not a precise deletion deadline.
- Optional OpenID Connect sign-in promotes the current guest workspace to a stable account workspace. A user subject is never accepted from a request parameter. Signed-in data is marked persistent and excluded from guest cleanup. Signing out starts a new guest workspace; saved account data remains available after signing in again.
- Configure all OIDC variables in `.env.example` to enable the sign-in action. Without them, guests can use the temporary workspace but cannot persist it to an account.

## Keep the backend private

A static public frontend cannot call a backend that is completely unreachable from the frontend's network. Deploy a same-origin reverse proxy/BFF or hosting-platform private service route at the frontend origin (for example `/api/v1/*`) and point it to the backend over a private network. Set `VITE_API_BASE_URL=/api/v1` in the frontend build. Keep the backend bound to a private interface and firewall its port from the public internet. Do not put backend, OIDC client, or Cloudflare credentials in frontend variables.

The proxy must preserve `Cookie`, `Set-Cookie`, and `X-CSRF-Token`, support `OPTIONS`, `POST`, and multipart bodies, enforce request and upload limits, and apply per-IP rate limits. Restrict the backend's allowed `Host` values and configure `CORS_ORIGINS` to the exact frontend origin(s). If the proxy and frontend share one origin, CORS is not needed for normal browser calls, but keep the allowlist narrow for local development.

## Production settings

- Set `APP_ENV=production`, a fresh `SESSION_SECRET` of at least 32 bytes, `SESSION_COOKIE_SECURE=true` behind HTTPS, explicit `ALLOWED_HOSTS`, and exact `CORS_ORIGINS`. Startup rejects wildcard production hosts/origins and insecure cookies. Keep the secret stable across backend restarts and private replicas.
- Store `.env` and provider credentials in the deployment's secret manager. Rotate credentials if exposed. Cloudflare credentials remain backend-only.
- Use a persistent, access-controlled storage volume with backups and disk quotas. The current file stores and quota counters are designed for a single backend process; do not run multiple replicas against independent local disks. Use a shared transactional database/object store and distributed limits before horizontal scaling.
- Terminate TLS at the trusted proxy, limit accepted upload size at both proxy and API, and avoid logging document contents, cookies, authorization headers, or provider secrets.
- Uploaded files and extracted content are sent to the configured embedding provider for vector retrieval; retrieved passages may also be sent to the configured LLM for answer generation/judging. Tell users before upload and configure providers accordingly.

## Scope and limitations

This is a single-process demo security boundary, not a production multi-tenant deployment certification. Guest cookies are bearer credentials: anyone with a copied browser cookie can act as that guest until it expires. HTTPS, host isolation, secure secrets, rate limiting, monitored storage capacity, and a private proxy remain deployment responsibilities. The app does not yet provide account deletion, password login, email verification, or a provider-specific account management page.
