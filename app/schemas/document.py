from datetime import datetime

from pydantic import BaseModel, Field, model_validator


class PageSpan(BaseModel):
    page_number: int = 1
    start_char: int
    end_char: int

    @model_validator(mode="after")
    def validate_span(self):
        if self.page_number < 1 or self.start_char < 0 or self.end_char <= self.start_char:
            raise ValueError("Page span must have a positive page and valid character range")
        return self


class DocumentRecord(BaseModel):
    id: str
    filename: str
    media_type: str
    size_bytes: int
    character_count: int
    uploaded_at: datetime
    page_spans: list[PageSpan] = Field(default_factory=list)


class DocumentDetail(DocumentRecord):
    text: str


class DocumentList(BaseModel):
    items: list[DocumentRecord]
    total: int
