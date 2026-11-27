import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str = "Retrieval Lab API"
    app_version: str = "0.1.0"
    environment: str = "development"
    cors_origins: tuple[str, ...] = (
        "http://localhost:3000", "http://localhost:5173", "http://localhost:5176"
    )
    allowed_hosts: tuple[str, ...] = ("localhost", "127.0.0.1", "testserver")
    session_secret: str = ""
    session_cookie_secure: bool = False
    anonymous_workspace_ttl_hours: int = 24
    auth_oidc_issuer: str = ""
    auth_oidc_client_id: str = ""
    auth_oidc_client_secret: str = ""
    auth_oidc_redirect_uri: str = ""
    public_app_url: str = ""
    storage_dir: Path = Path("data/documents")
    max_upload_bytes: int = 20 * 1024 * 1024
    chunk_size: int = 900
    chunk_overlap: int = 120
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_device: str = "cpu"
    embedding_provider: str = "cloudflare"
    cloudflare_embedding_account_id: str = ""
    cloudflare_embedding_api_token: str = ""
    cloudflare_embedding_model: str = "@cf/baai/bge-small-en-v1.5"
    cloudflare_daily_neuron_budget: int = 8000
    cloudflare_llm_account_id: str = ""
    cloudflare_llm_api_token: str = ""
    cloudflare_llm_daily_neuron_budget: int = 8000
    llm_max_output_tokens: int = 768
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    faithfulness_judge_model: str = ""
    embedding_storage_dir: Path = Path("data/embeddings")
    evaluation_storage_dir: Path = Path("data/evaluations")
    enable_pdf_ocr: bool = True


settings = Settings(
    app_name=os.getenv("APP_NAME", "Retrieval Lab API"),
    app_version=os.getenv("APP_VERSION", "0.1.0"),
    environment=os.getenv("APP_ENV", "development"),
    session_secret=os.getenv("SESSION_SECRET", ""),
    session_cookie_secure=os.getenv("SESSION_COOKIE_SECURE", "false").lower() in {"1", "true", "yes"},
    anonymous_workspace_ttl_hours=int(os.getenv("ANONYMOUS_WORKSPACE_TTL_HOURS", "24")),
    auth_oidc_issuer=os.getenv("AUTH_OIDC_ISSUER", "").rstrip("/"),
    auth_oidc_client_id=os.getenv("AUTH_OIDC_CLIENT_ID", ""),
    auth_oidc_client_secret=os.getenv("AUTH_OIDC_CLIENT_SECRET", ""),
    auth_oidc_redirect_uri=os.getenv("AUTH_OIDC_REDIRECT_URI", ""),
    public_app_url=os.getenv("PUBLIC_APP_URL", ""),
    cors_origins=tuple(
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:3000,http://localhost:5173,http://localhost:5176"
        ).split(",")
        if origin.strip()
    ),
    allowed_hosts=tuple(
        host.strip()
        for host in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")
        if host.strip()
    ),
    storage_dir=Path(os.getenv("STORAGE_DIR", "data/documents")),
    max_upload_bytes=int(os.getenv("MAX_UPLOAD_BYTES", str(20 * 1024 * 1024))),
    chunk_size=int(os.getenv("CHUNK_SIZE", "900")),
    chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "120")),
    embedding_model=os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
    embedding_device=os.getenv("EMBEDDING_DEVICE", "cpu"),
    embedding_provider=os.getenv("EMBEDDING_PROVIDER", "cloudflare").strip().lower(),
    cloudflare_embedding_account_id=os.getenv("CLOUDFLARE_EMBEDDING_ACCOUNT_ID", os.getenv("CLOUDFLARE_ACCOUNT_ID", "")).strip(),
    cloudflare_embedding_api_token=os.getenv("CLOUDFLARE_EMBEDDING_API_TOKEN", os.getenv("CLOUDFLARE_API_TOKEN", "")),
    cloudflare_embedding_model=os.getenv("CLOUDFLARE_EMBEDDING_MODEL", "@cf/baai/bge-small-en-v1.5"),
    cloudflare_daily_neuron_budget=int(os.getenv("CLOUDFLARE_DAILY_NEURON_BUDGET", "8000")),
    cloudflare_llm_account_id=os.getenv("CLOUDFLARE_LLM_ACCOUNT_ID", "").strip(),
    cloudflare_llm_api_token=os.getenv("CLOUDFLARE_LLM_API_TOKEN", ""),
    cloudflare_llm_daily_neuron_budget=int(os.getenv("CLOUDFLARE_LLM_DAILY_NEURON_BUDGET", "8000")),
    llm_max_output_tokens=int(os.getenv("LLM_MAX_OUTPUT_TOKENS", "768")),
    llm_base_url=(
        os.getenv("LLM_BASE_URL", "").strip()
        or (
            "https://api.cloudflare.com/client/v4/accounts/"
            f"{os.getenv('CLOUDFLARE_LLM_ACCOUNT_ID', '').strip()}/ai/v1"
            if os.getenv("CLOUDFLARE_LLM_ACCOUNT_ID", "").strip() else ""
        )
    ).rstrip("/"),
    llm_api_key=os.getenv("CLOUDFLARE_LLM_API_TOKEN", os.getenv("LLM_API_KEY", "")),
    llm_model=os.getenv("LLM_MODEL") or "@cf/google/gemma-4-26b-a4b-it",
    faithfulness_judge_model=os.getenv("FAITHFULNESS_JUDGE_MODEL", ""),
    embedding_storage_dir=Path(os.getenv("EMBEDDING_STORAGE_DIR", "data/embeddings")),
    evaluation_storage_dir=Path(os.getenv("EVALUATION_STORAGE_DIR", "data/evaluations")),
    enable_pdf_ocr=os.getenv("ENABLE_PDF_OCR", "true").lower() in {"1", "true", "yes"},
)
