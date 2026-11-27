from app.retrieval.base import Retriever
from app.retrieval.chunking import chunk_text
from app.retrieval.keyword import KeywordRetriever
from app.retrieval.vector import VectorRetriever
from app.retrieval.hybrid import HybridRetriever
from app.schemas.retrieval import RetrievalRequest, RetrievalResponse
from app.services.documents import document_store, get_document_store


RETRIEVERS: dict[str, Retriever] = {
    "keyword": KeywordRetriever(),
    "vector": VectorRetriever(),
    "hybrid": HybridRetriever(),
}


def run_retrieval(request: RetrievalRequest, workspace_id: str | None = None) -> RetrievalResponse:
    if request.strategy not in RETRIEVERS:
        supported = ", ".join(sorted(RETRIEVERS))
        raise ValueError(f"Unknown strategy '{request.strategy}'. Available strategies: {supported}.")
    scoped_documents = get_document_store(workspace_id) if workspace_id else document_store
    records = scoped_documents.list().items
    if request.document_ids is not None:
        selected = set(request.document_ids)
        records = [record for record in records if record.id in selected]
    documents = []
    for record in records:
        detail = scoped_documents.get(record.id)
        if detail is not None:
            documents.append((record.id, record.filename, chunk_text(detail.text, page_spans=record.page_spans)))
    retriever = RETRIEVERS[request.strategy]
    results = retriever.retrieve(request.query, documents, request.top_k, workspace_id=workspace_id)
    return RetrievalResponse(
        query=request.query, strategy=retriever.name, results=results,
        total_chunks=sum(len(chunks) for _, _, chunks in documents),
    )
