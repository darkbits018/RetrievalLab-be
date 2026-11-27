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
)
