from app.retrieval.chunking import TextChunk
from app.retrieval.keyword import KeywordRetriever
from app.retrieval.vector import VectorRetriever
from app.schemas.retrieval import EvidenceChunk


class HybridRetriever:
    """Combine lexical and semantic rankings with reciprocal rank fusion."""

    name = "hybrid"

    def __init__(self, rrf_constant: int = 60) -> None:
        self.keyword = KeywordRetriever()
        self.vector = VectorRetriever()
        self.rrf_constant = rrf_constant

    @staticmethod
    def _key(item: EvidenceChunk) -> tuple[str, int]:
        return item.document_id, item.chunk_index

    def retrieve(
        self,
        query: str,
        documents: list[tuple[str, str, list[TextChunk]]],
        top_k: int,
        workspace_id: str | None = None,
    ) -> list[EvidenceChunk]:
        # Retrieve the full candidate ranking from each source before fusing.
        candidate_count = sum(len(chunks) for _, _, chunks in documents)
        lexical = self.keyword.retrieve(query, documents, candidate_count, workspace_id=workspace_id)
        semantic = self.vector.retrieve(query, documents, candidate_count, workspace_id=workspace_id)
        fused: dict[tuple[str, int], tuple[EvidenceChunk, float]] = {}
        for ranking in (lexical, semantic):
            for rank, evidence in enumerate(ranking, start=1):
                key = self._key(evidence)
                prior = fused.get(key, (evidence, 0.0))[1]
                fused[key] = (evidence, prior + 1 / (self.rrf_constant + rank))
        ordered = sorted(fused.values(), key=lambda item: item[1], reverse=True)[:top_k]
        return [evidence.model_copy(update={"score": score}) for evidence, score in ordered]
