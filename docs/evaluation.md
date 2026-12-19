# Evaluation protocol

Evaluation is reproducible from the same synthetic source and pinned model artifacts. See [actual measured results](evidence.md), [startup](local-execution.md) and [raw result archive](../evidence/verified/50506661142-results.zip).

- v1: 24 synthetic documents, 40 questions (12 development, 28 original holdout). The original holdout was observed during an early model failure and became regression-only.
- v2: same corpus, 20 new frozen holdout questions (14 answerable, six unanswerable), created before the revised extractive model selection. The final model was chosen on the 12 development questions; v2 was opened after passing dev. v2 has now been evaluated and must be treated as regression-only if further tuning is undertaken. Labels are author-defined and same-corpus/family overlap remains a limitation.
- FTS and hybrid use identical tenant/ACL eligibility, corpus and k=5. Recall@5 and MRR@5 are calculated over answerable cases with labeled relevant documents, not passage-level relevance. Record ranking, canary exposure and timings per case; no relevance denominator for unanswerable questions.
- Fixed automatic quality thresholds: hybrid recall >=.80, MRR >=.65, answerable coverage >=.75, unanswerable abstention >=.90, citation relevance >=.90, required factual atom coverage >=.75, released exact support and citation validity 100%, zero detected forbidden canary exposure and generation p95 <=60 s on declared hardware. No threshold changes. Independent human semantic grounding target >=85% remains pending.
- Run deterministic security/authorization/race tests separately from real inference. Raw outputs recorded only for explicit synthetic evaluation. In normal runtime traces exclude prompts and source text.
- Preserve per-run manifest, case records, summary and quality gate, model/dataset hashes, timings, token counts and all failed outputs; billed local inference API cost zero, not a measured energy cost.
- The design performance target (100 documents and roughly 2,000 chunks per tenant; concurrency, DB p95 and recovery measurements) is not established by the small-corpus result. No claims at that scale.

Commands and clean-profile requirements are in [local execution](local-execution.md). The GitHub model workflow records exact downloaded model revisions and hashes; reproduce the selected run with the pinned 4B artifact in models-manifest.json rather than relying on a future upstream release.
