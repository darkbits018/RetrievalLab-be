import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    app_name: str = "Retrieval Lab API"
    app_version: str = "0.1.0"
    environment: str = "development"
    cors_origins: tuple[str, ...] = ("http://localhost:3000", "http://localhost:5173")
    storage_dir: Path = Path("data/documents")
    max_upload_bytes: int = 20 * 1024 * 1024
    chunk_size: int = 900
    chunk_overlap: int = 120
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_device: str = "cpu"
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
    cors_origins=tuple(
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:3000,http://localhost:5173"
        ).split(",")
        if origin.strip()
    ),
    storage_dir=Path(os.getenv("STORAGE_DIR", "data/documents")),
    max_upload_bytes=int(os.getenv("MAX_UPLOAD_BYTES", str(20 * 1024 * 1024))),
    chunk_size=int(os.getenv("CHUNK_SIZE", "900")),
    chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "120")),
    embedding_model=os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
    embedding_device=os.getenv("EMBEDDING_DEVICE", "cpu"),
    llm_base_url=os.getenv("LLM_BASE_URL", "").rstrip("/"),
    llm_api_key=os.getenv("LLM_API_KEY", ""),
    llm_model=os.getenv("LLM_MODEL", ""),
    faithfulness_judge_model=os.getenv("FAITHFULNESS_JUDGE_MODEL", ""),
    embedding_storage_dir=Path(os.getenv("EMBEDDING_STORAGE_DIR", "data/embeddings")),
    evaluation_storage_dir=Path(os.getenv("EVALUATION_STORAGE_DIR", "data/evaluations")),
    enable_pdf_ocr=os.getenv("ENABLE_PDF_OCR", "true").lower() in {"1", "true", "yes"},
)
