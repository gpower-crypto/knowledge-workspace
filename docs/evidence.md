# Verification evidence and accurate engineering claims

## Verified checkpoint

Runtime/model code checkpoint: **92e64e437ccbb85fcb690476715eeebf276f22a0**, December 19, 2026. Later handoff changes are documentation, dependency snapshots, selected artifact manifest and evidence assets; the tested runtime logic is unchanged.

| Evidence | Result | Source |
| --- | --- | --- |
| Integrated application | 20 Python tests (25.81 s), 2 Vitest tests, 2 Playwright journeys (26.8 s), migrations, frozen npm install and TypeScript/Vite build (4.28 s) | [50506661135](https://github.com/gpower-crypto/knowledge-workspace/actions/runs/50506661135) |
| Actual local model | CPU model comparison, development gate, 20-case previously untouched holdout gate and real API smoke passed | [50506661142](https://github.com/gpower-crypto/knowledge-workspace/actions/runs/50506661142) |
| Durable raw evaluation evidence | Exact selected run files, including per-case JSONL, manifests, summaries, gates, both models' dev results and real API result (service logs excluded) | [50506661142-results.zip](../evidence/verified/50506661142-results.zip) |
| Browser captures | Exact PNGs copied from passing Playwright artifact 17317406326; deterministic worker, real API | [desktop](assets/answer-desktop.png), [mobile](assets/evidence-mobile.png) |
| Retained initial failures | Original model failure and completed v1 retrieval; earlier v3 failure record | [first result archive](../evidence/verified/50501648413-results.zip), [v3 dev record](evidence/50503908388-dev-negative.json) |

Archive SHA256: `23f67eb2f14d4b4b4ce389be3b767f3a34e29e28225658700ae1b706ce4e255f`. The final archive is a filtered ZIP of actual synthetic evaluation files; the original run artifact 17318070755 also included runner service logs and dependency metadata. Screenshot SHA256: desktop `2ee1b9194fbdb39d03ebe5dcf9315c6b7f5373ea47ebe0a685f88fafc2c1dbcd`; mobile `0301fbbc02e4d2eaf296ae9d1d3348c7e64f332d2144753660fcc7fbb4b81835`.

## Retrieval and generation

The final runner executed a real all-MiniLM-L6-v2 embedding pipeline and pgvector index on the 24-document synthetic corpus. Original 28-case v1 holdout retrieval (now regression-only): lexical Recall@5 .90476/MRR .81349, hybrid 1.0/.95238. Final v2 holdout (20 cases, 14 answerable): lexical .92857/.92857, hybrid 1.0/.96429. Retrieval p95 5.17ms lexical, 24.24ms hybrid, including query embedding for hybrid. No observed retrieval errors or forbidden canary matches on either branch.

| Same 12 dev questions and extractive-v4 contract | Qwen2.5 1.5B | Qwen3 4B Instruct 2507 |
| --- | ---: | ---: |
| Answerable coverage and required atom coverage | 8/8 | 8/8 |
| Abstention | 1/4 | 4/4 |
| Relevant citations | 8/12 | 8/8 |
| Exact support and validity (released answers) | 100% | 100% |
| Generation median / p95 (11 measured calls) | 4.754 / 14.329 s | 11.699 / 40.085 s |
| Automatic development gate | Fail | Pass |

The larger model was selected on dev before the v2 holdout opened; no holdout-driven tuning or relaxed thresholds. See the [artifact manifest](../models-manifest.json). The 4B model completed all 20 holdout cases: 14/14 answerable, 14/14 required factual atoms coverage (case-level), 6/6 abstention, 14/14 relevant citations, exact support and validity 100%, zero invalid outputs and zero observed raw/released/retrieval canary cases. Actual input tokens total 8,714; output tokens total 332; 20 measured model calls, median 18.3555 s, p95 20.952 s. Real API smoke returned “within 10 calendar days of purchase,” with the reimbursement PDF citation, in 22.566 s. No paid inference; billed model API cost recorded as $0, not a measure of hardware/electricity cost.

The corpus/labels are synthetic and author-defined. Relevant document-level labels are not independent semantic entailment annotations. The holdout shares the corpus and some policy families with development. The automated exact-support metric establishes that selected extracts are literally in the cited evidence, not that arbitrary questions are semantically answered correctly. Independent human grounding review (target >=85%) has not been completed. No load/scale/SLA or general security certification is inferred.

## Why the negative results matter

Initial 1.5B full-schema generation failed and timed out after 18 of 28 cases; the earlier 28-case retrieval still completed. Compact identifiers reduced invalid formatting, but v3 yielded only 25% abstention and 42.1% citation relevance. The extractive-v4 protocol removed unrelated free-form citation generation, but the small model still failed relevance and abstention. The stronger model passed the same fixed criteria. The earlier negative raw archive and development record are preserved, not replaced by the successful run.

## Evidence-backed résumé bullets

- Built a Python document ingestion pipeline for PDF/Docs parsing, token-aware chunking, local embeddings and permission-scoped hybrid full-text/vector retrieval in PostgreSQL/pgvector; measured document Recall@5 of 100% versus 92.9% lexical on a 20-question synthetic holdout (14 answerable).
- Implemented source permission and deletion synchronization with a stateful simulator and bounded Google Drive adapter, rechecking access before model context and answer disclosure; returned exact cited extracts or abstained, with revocation/deletion tests on real PostgreSQL.
- Built versioned retrieval/answer regression datasets and local-model evaluation with per-case traces, latency and token counts; Qwen3 4B passed 14/14 answerable cases and 6/6 abstentions, with zero observed forbidden canary exposures on the final synthetic set.

Do not claim real external account integration was verified, the product was deployed, human grounding was independently certified, a production-scale benchmark was executed or that leakage is impossible.

## Review and publication

Read [acceptance and review status](acceptance.md) and [public visibility audit](publication-review.md). The repository remains private and unmerged pending explicit authorization and independent review.
