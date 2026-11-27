from functools import lru_cache

from app.core.config import settings
from app.retrieval.chunking import TextChunk
from app.schemas.retrieval import EvidenceChunk
from app.services.embedding_store import embedding_store


@lru_cache(maxsize=2)
def _load_model(model_name: str, device: str):
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as error:
        raise RuntimeError("Vector retrieval dependencies are missing. Install the backend requirements.") from error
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
        try:
            model = _load_model(self.model_name, self.device)
        except RuntimeError as error:
            raise ValueError(str(error)) from error
        query_vector = model.encode([query], normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)[0]
        grouped: dict[str, list[tuple[str, str, TextChunk]]] = {}
        for candidate in candidates:
            grouped.setdefault(candidate[0], []).append(candidate)
        scored = []
        for document_id, document_candidates in grouped.items():
            chunks = [candidate[2] for candidate in document_candidates]
            vectors = embedding_store.get_or_create(document_id, self.model_name, chunks, model)
            scores = vectors @ query_vector
            scored.extend(zip(document_candidates, scores.tolist()))
        ranked = sorted(scored, key=lambda item: item[1], reverse=True)
        return [
            EvidenceChunk(
                document_id=document_id, filename=filename, chunk_index=chunk.index,
                text=chunk.text, score=float(score), start_char=chunk.start_char,
                end_char=chunk.end_char, section_path=list(chunk.section_path),
                source_pages=list(chunk.source_pages),
            )
            for (document_id, filename, chunk), score in ranked[:top_k]
        ]
