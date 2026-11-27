from pydantic import BaseModel, Field


class RetrievalRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    document_ids: list[str] | None = None
    top_k: int = Field(default=5, ge=1, le=50)
    strategy: str = "keyword"


class EvidenceChunk(BaseModel):
    document_id: str
    filename: str
    chunk_index: int
    text: str
    score: float
    start_char: int
    end_char: int
    section_path: list[str] = Field(default_factory=list)
    source_pages: list[int] = Field(default_factory=list)


class RetrievalResponse(BaseModel):
    query: str
    strategy: str
    results: list[EvidenceChunk]
    total_chunks: int
