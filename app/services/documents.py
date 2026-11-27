import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.config import settings
from app.schemas.document import DocumentDetail, DocumentList, DocumentRecord, PageSpan
from app.services.workspace_session import scoped_root


class DocumentStore:
    def __init__(self, root: Path = settings.storage_dir) -> None:
        self.root = root

    def _paths(self, document_id: str) -> tuple[Path, Path]:
        folder = self.root / document_id
        return folder / "metadata.json", folder / "content.txt"

    def create(self, filename: str, media_type: str, size_bytes: int, text: str,
               page_spans: list[PageSpan] | None = None) -> DocumentDetail:
        document_id = str(uuid4())
        metadata_path, text_path = self._paths(document_id)
        metadata_path.parent.mkdir(parents=True, exist_ok=True)
        record = DocumentRecord(
            id=document_id,
            filename=Path(filename).name,
            media_type=media_type or "application/octet-stream",
            size_bytes=size_bytes,
            character_count=len(text),
            uploaded_at=datetime.now(timezone.utc),
            page_spans=page_spans or [],
        )
        text_path.write_text(text, encoding="utf-8")
        metadata_path.write_text(record.model_dump_json(indent=2), encoding="utf-8")
        return DocumentDetail(**record.model_dump(), text=text)

    def list(self) -> DocumentList:
        records = [DocumentRecord.model_validate_json(path.read_text(encoding="utf-8"))
                   for path in self.root.glob("*/metadata.json")] if self.root.exists() else []
        records.sort(key=lambda item: item.uploaded_at, reverse=True)
        return DocumentList(items=records, total=len(records))

    def get(self, document_id: str) -> DocumentDetail | None:
        metadata_path, text_path = self._paths(document_id)
        if not metadata_path.is_file() or not text_path.is_file():
            return None
        record = DocumentRecord.model_validate_json(metadata_path.read_text(encoding="utf-8"))
        return DocumentDetail(**record.model_dump(), text=text_path.read_text(encoding="utf-8"))


document_store = DocumentStore()


def get_document_store(workspace_id: str) -> DocumentStore:
    return DocumentStore(scoped_root(settings.storage_dir, workspace_id))
