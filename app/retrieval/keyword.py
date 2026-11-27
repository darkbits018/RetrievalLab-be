import math
import re
from collections import Counter

from app.retrieval.chunking import TextChunk
from app.schemas.retrieval import EvidenceChunk

TOKEN_RE = re.compile(r"[\w']+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return [token.casefold() for token in TOKEN_RE.findall(text)]


class KeywordRetriever:
    """Small-corpus BM25-style scorer; no external search service required."""

    name = "keyword"

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b

    def retrieve(
        self,
        query: str,
        documents: list[tuple[str, str, list[TextChunk]]],
        top_k: int,
        workspace_id: str | None = None,
    ) -> list[EvidenceChunk]:
        candidates = [
            (document_id, filename, chunk, tokenize(chunk.text))
            for document_id, filename, chunks in documents
            for chunk in chunks
        ]
        if not candidates:
            return []
        query_terms = set(tokenize(query))
        if not query_terms:
            return []
        frequencies = [Counter(tokens) for _, _, _, tokens in candidates]
        document_frequency = Counter(
            term for term in query_terms
            for counts in frequencies if counts.get(term, 0) > 0
        )
        average_length = sum(map(len, (tokens for *_, tokens in candidates))) / len(candidates) or 1
        results: list[EvidenceChunk] = []
        for (document_id, filename, chunk, tokens), counts in zip(candidates, frequencies):
            score = 0.0
            for term in query_terms:
                tf = counts.get(term, 0)
                if not tf:
                    continue
                df = document_frequency[term]
                idf = math.log(1 + (len(candidates) - df + 0.5) / (df + 0.5))
                denominator = tf + self.k1 * (1 - self.b + self.b * len(tokens) / average_length)
                score += idf * tf * (self.k1 + 1) / denominator
            if score > 0:
                results.append(EvidenceChunk(
                    document_id=document_id, filename=filename, chunk_index=chunk.index,
                    text=chunk.text, score=score, start_char=chunk.start_char,
                    end_char=chunk.end_char, section_path=list(chunk.section_path),
                    source_pages=list(chunk.source_pages),
                ))
        return sorted(results, key=lambda item: item.score, reverse=True)[:top_k]
