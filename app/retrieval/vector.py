from functools import lru_cache

from sentence_transformers import SentenceTransformer

from app.core.config import settings
from app.retrieval.chunking import TextChunk
from app.schemas.retrieval import EvidenceChunk


@lru_cache(maxsize=2)
def _load_model(model_name: str, device: str) -> SentenceTransformer:
    return SentenceTransformer(model_name, device=device)


class VectorRetriever:
    """Dense cosine-similarity retrieval using a local sentence-transformer model."""

    name = "vector"

    def __init__(self, model_name: str = settings.embedding_model,
                 device: str = settings.embedding_device) -> None:
        self.model_name = model_name
        self.device = device

    def retrieve(
        self,
        query: str,
        documents: list[tuple[str, str, list[TextChunk]]],
        top_k: int,
    ) -> list[EvidenceChunk]:
        candidates = [
            (document_id, filename, chunk)
            for document_id, filename, chunks in documents
            for chunk in chunks
        ]
        if not candidates:
            return []
        model = _load_model(self.model_name, self.device)
        vectors = model.encode(
            [query, *(chunk.text for _, _, chunk in candidates)],
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        scores = vectors[1:] @ vectors[0]
        ranked = sorted(zip(candidates, scores.tolist()), key=lambda item: item[1], reverse=True)
        return [
            EvidenceChunk(
                document_id=document_id, filename=filename, chunk_index=chunk.index,
                text=chunk.text, score=float(score), start_char=chunk.start_char,
                end_char=chunk.end_char, section_path=list(chunk.section_path),
            )
            for (document_id, filename, chunk), score in ranked[:top_k]
        ]
