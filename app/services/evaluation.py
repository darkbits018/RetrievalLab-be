from collections import defaultdict
from time import perf_counter

from app.evaluation.metrics import ndcg_at_k, precision_at_k, reciprocal_rank, recall_at_k
from app.schemas.evaluation import (
    EvaluationRequest,
    EvaluationResponse,
    QueryEvaluation,
    StrategyEvaluation,
)
from app.schemas.retrieval import RetrievalRequest
from app.retrieval.chunking import chunk_text
from app.services.documents import document_store, get_document_store
from app.services.retrieval import RETRIEVERS, run_retrieval


def _is_relevant(result, passages) -> bool:
    for passage in passages:
        if result.document_id != passage.document_id:
            continue
        if result.start_char < passage.end_char and result.end_char > passage.start_char:
            return True
    return False


def validate_evaluation_request(request: EvaluationRequest, workspace_id: str | None = None) -> None:
    unknown = sorted(set(request.strategies) - RETRIEVERS.keys())
    if unknown:
        raise ValueError(f"Unknown strategies: {', '.join(unknown)}.")
    cutoffs = sorted(set(request.cutoffs))
    if any(cutoff < 1 or cutoff > 50 for cutoff in cutoffs):
        raise ValueError("Cutoffs must be between 1 and 50.")

    store = get_document_store(workspace_id) if workspace_id else document_store
    stored_ids = {record.id for record in store.list().items}
    for case in request.cases:
        for passage in case.relevant_passages:
            if passage.document_id not in stored_ids:
                raise ValueError(f"Case '{case.id}' references unknown document '{passage.document_id}'.")
            detail = store.get(passage.document_id)
            if detail is None or passage.end_char > len(detail.text) or passage.start_char >= passage.end_char:
                raise ValueError(f"Case '{case.id}' has an invalid relevant passage range.")

    case_ids = [case.id for case in request.cases]
    if len(case_ids) != len(set(case_ids)):
        raise ValueError("Benchmark case IDs must be unique.")


def run_evaluation(request: EvaluationRequest, workspace_id: str | None = None) -> EvaluationResponse:
    validate_evaluation_request(request, workspace_id)
    store = get_document_store(workspace_id) if workspace_id else document_store
    cutoffs = sorted(set(request.cutoffs))
    relevant_totals: dict[str, int] = {}
    for case in request.cases:
        relevant_chunk_ids: set[tuple[str, int]] = set()
        for document_id in {passage.document_id for passage in case.relevant_passages}:
            detail = store.get(document_id)
            if detail is None:
                continue
            chunks = chunk_text(detail.text, page_spans=detail.page_spans)
            for chunk in chunks:
                if any(
                    chunk.start_char < passage.end_char and chunk.end_char > passage.start_char
                    for passage in case.relevant_passages
                    if passage.document_id == document_id
                ):
                    relevant_chunk_ids.add((document_id, chunk.index))
        relevant_totals[case.id] = len(relevant_chunk_ids)

    per_strategy: dict[str, list[QueryEvaluation]] = defaultdict(list)
    max_k = max(cutoffs)
    for strategy in request.strategies:
        for case in request.cases:
            document_ids = sorted({passage.document_id for passage in case.relevant_passages})
            started = perf_counter()
            response = run_retrieval(RetrievalRequest(
                query=case.query,
                document_ids=document_ids,
                top_k=max_k,
                strategy=strategy,
            ), workspace_id=workspace_id)
            latency_ms = (perf_counter() - started) * 1000
            flags = [_is_relevant(result, case.relevant_passages) for result in response.results]
            relevant_count = sum(
                1 for result in response.results
                if _is_relevant(result, case.relevant_passages)
            )
            per_strategy[strategy].append(QueryEvaluation(
                case_id=case.id,
                query=case.query,
                relevant_chunk_count=relevant_totals[case.id],
                retrieved_chunk_ids=[f"{item.document_id}:{item.chunk_index}" for item in response.results],
                latency_ms=round(latency_ms, 3),
                recall_at_k={str(k): recall_at_k(flags, relevant_totals[case.id], k) for k in cutoffs},
                precision_at_k={str(k): precision_at_k(flags, k) for k in cutoffs},
                reciprocal_rank=reciprocal_rank(flags),
                ndcg_at_k={str(k): ndcg_at_k(flags, relevant_totals[case.id], k) for k in cutoffs},
            ))

    summaries = []
    for strategy, queries in per_strategy.items():
        count = len(queries)
        mean = lambda values: sum(values) / count if count else 0.0
        summaries.append(StrategyEvaluation(
            strategy=strategy,
            query_count=count,
            latency_ms_mean=round(mean([query.latency_ms for query in queries]), 3),
            recall_at_k={str(k): mean([query.recall_at_k[str(k)] for query in queries]) for k in cutoffs},
            precision_at_k={str(k): mean([query.precision_at_k[str(k)] for query in queries]) for k in cutoffs},
            mrr=mean([query.reciprocal_rank for query in queries]),
            ndcg_at_k={str(k): mean([query.ndcg_at_k[str(k)] for query in queries]) for k in cutoffs},
            queries=queries,
        ))
    return EvaluationResponse(case_count=len(request.cases), cutoffs=cutoffs, results=summaries)
