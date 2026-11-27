from functools import lru_cache

from app.core.config import settings
from app.retrieval.chunking import TextChunk
from app.schemas.retrieval import EvidenceChunk
from app.services.embedding_store import EmbeddingStore, embedding_store
from app.services.embedding_provider import CloudflareEmbeddingModel


@lru_cache(maxsize=2)
def _load_model(model_name: str, device: str):
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as error:
        raise RuntimeError("Local embedding dependency is missing. Install requirements-local-embeddings.txt.") from error
    return SentenceTransformer(model_name, device=device)


class VectorRetriever:
    """Dense cosine-similarity retrieval using a local or hosted embedding model."""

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
        workspace_id: str | None = None,
    ) -> list[EvidenceChunk]:
        candidates = [
            (document_id, filename, chunk)
            for document_id, filename, chunks in documents
            for chunk in chunks
        ]
        if not candidates:
            return []
        provider = settings.embedding_provider
        model_name = (
            f"cloudflare:{settings.cloudflare_embedding_model}"
            if provider == "cloudflare" else self.model_name
        )
        scoped_embedding_store = (
            EmbeddingStore(settings.embedding_storage_dir / workspace_id)
            if workspace_id else embedding_store
        )
        if provider == "cloudflare":
            try:
                model = CloudflareEmbeddingModel()
            except ValueError:
                raise
        elif provider == "local":
            try:
                model = _load_model(self.model_name, self.device)
            except RuntimeError as error:
                raise ValueError(str(error)) from error
        else:
            raise ValueError("EMBEDDING_PROVIDER must be 'cloudflare' or 'local'.")
        query_vector = model.encode([query], normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)[0]
        grouped: dict[str, list[tuple[str, str, TextChunk]]] = {}
        for candidate in candidates:
            grouped.setdefault(candidate[0], []).append(candidate)
        scored = []
        for document_id, document_candidates in grouped.items():
            chunks = [candidate[2] for candidate in document_candidates]
            vectors = scoped_embedding_store.get_or_create(document_id, model_name, chunks, model)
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
