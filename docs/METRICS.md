# Retrieval Lab metrics

Retrieval Lab compares ranked chunks against relevance labels you provide. Results are only as representative as the benchmark questions and labeled passages. Use the same corpus, queries, cutoffs, and relevant spans when comparing strategies.

## Retrieval quality

For each query, a retrieved chunk is relevant when its source document and character span overlap a labeled relevant passage. Results are then aggregated across cases for each strategy.

| Metric | Meaning | How to read it |
| --- | --- | --- |
| Recall@k | Fraction of relevant chunks found within the first `k` results | Higher means fewer labeled relevant chunks were missed |
| Precision@k | Fraction of the first `k` results that are relevant | Higher means less irrelevant evidence in the top results |
| MRR | Mean reciprocal rank of the first relevant result | Higher means the first useful result tends to rank nearer the top |
| nDCG@k | Discounted gain of relevant results, normalized by ideal ordering | Higher means useful results are ranked earlier within the cutoff |
| Mean latency | Average retrieval time per query for that strategy | Lower is faster in the current local runtime; compare on the same machine/model state |

All relevance labels are binary passage spans. The metric code measures chunk relevance by span overlap; a partially overlapping chunk counts as relevant. Precision divides by `k`, so it may be below 1 when fewer than `k` results exist.

## Generated-answer diagnostics

These are returned by `/answers` and are separate from retrieval benchmark scores:

- **Citation precision:** verified citations divided by citations returned. A citation is verified when its quote appears in the cited retrieved chunk.
- **Evidence coverage:** distinct retrieved chunks referenced by verified citations divided by retrieved chunks.
- **Faithfulness score:** fraction of atomic factual claims the configured judge model labels supported by retrieved evidence. This incurs an additional LLM request and is a model-based estimate.
- **Latency and tokens:** retrieval, generation, judge timing, and provider token counts when present. Provider timing excludes some local orchestration work.

Do not compare answers across different generation or judge models, prompts, provider settings, or evidence sets as if those factors were held constant. Record model configuration alongside experiment notes.

## Benchmark practice

1. Include questions that reflect actual use, including ambiguous and unanswerable questions where relevant.
2. Label concise passages that directly answer each question; use the document detail text so character offsets align exactly.
3. Keep a fixed benchmark and cutoff list while tuning retrieval.
4. Inspect per-query results as well as averages; a single aggregate can hide regressions on a query type.
5. Record embedding provider/model, chunk size/overlap, corpus version, and runtime conditions when comparing runs. Cloudflare and local models have different vector spaces; changing the model requires a fresh embedding cache.
