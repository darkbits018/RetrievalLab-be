from typing import Protocol

from app.retrieval.chunking import TextChunk
from app.schemas.retrieval import EvidenceChunk


class Retriever(Protocol):
    name: str

    def retrieve(self, query: str, documents: list[tuple[str, str, list[TextChunk]]], top_k: int, workspace_id: str | None = None) -> list[EvidenceChunk]: ...
