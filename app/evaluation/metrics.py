import math


def recall_at_k(relevant: list[bool], relevant_total: int, k: int) -> float:
    if relevant_total <= 0:
        return 0.0
    return sum(relevant[:k]) / relevant_total


def precision_at_k(relevant: list[bool], k: int) -> float:
    return sum(relevant[:k]) / k


def reciprocal_rank(relevant: list[bool]) -> float:
    for rank, is_relevant in enumerate(relevant, start=1):
        if is_relevant:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(relevant: list[bool], relevant_total: int, k: int) -> float:
    dcg = sum(1.0 / math.log2(rank + 1) for rank, hit in enumerate(relevant[:k], start=1) if hit)
    ideal_hits = min(relevant_total, k)
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
    return dcg / idcg if idcg else 0.0
