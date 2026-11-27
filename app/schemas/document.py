from datetime import datetime

from pydantic import BaseModel


class DocumentRecord(BaseModel):
    id: str
    filename: str
    media_type: str
    size_bytes: int
    character_count: int
    uploaded_at: datetime


class DocumentDetail(DocumentRecord):
    text: str


class DocumentList(BaseModel):
    items: list[DocumentRecord]
    total: int
