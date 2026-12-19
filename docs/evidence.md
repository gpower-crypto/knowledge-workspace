# Source recovery & evidence targets — 2026-12-19

Status: proposed. Exact repository baseline main 76dbf0accd4c16672ec17b6659ba5a8af25b453e; root listing and README read (only "# knowledge-workspace"), no other branches/files at inspection. Private repository with push permission. No previous project spec found. Other projects not inspected or changed.

## Governing sources actually inspected

- Owner-supplied knowledge-workspace-startup(1).md, entire 87-line instruction: first workflow, local-first, zero cost, single design approval, concurrent independent projects, permission-aware context, real local model where practical, actual evidence, no implementation until approval.
- [Portfolio development plan](https://chatgpt.com/library?file_id=libfile_dbcb6dae682c8191b6c8aaeaedc7cd64&account_id=personal), all 64 lines: source map, Knowledge Workspace row, repository roles, work order/completion. Establishes one-source workflow, freshness/deletion, baseline/eval, GitHub shared authority.
- [Engineering Patterns, Technical Projects and Portfolio Strategy](https://chatgpt.com/library?file_id=libfile_c0bf73a02760819192c6316139056a60&account_id=personal): retrieved lines 1–259; reviewed enterprise knowledge/retrieval row, Applied AI engineering, professional engineering quality, project opportunity landscape/coverage and professional presentation. RAG must solve actual knowledge problem; deterministic structure around model, scoped retrieval and labeled regression; 20–50 cases valuable; avoid generic agents.
- [Target Resume and Engineering Portfolio Validation](https://chatgpt.com/library?file_id=libfile_2b7e0f57ae10819182eda67a266a81ad&account_id=personal): retrieved lines 1–127; reviewed coverage matrix, project validation, resume substance, implementation gates (lines 75–127 read again). Specific gates: actual lexical+semantic, fixed labeled corpus, canaries across identities, deletion/revoke after documented sync, citations/abstention, model/prompt/retrieval versions, latency/tokens/cost and raw runs. No universal zero-leak claim.
- [Independent vacancy audit (market_portfolio_audit.md)](https://chatgpt.com/library?file_id=libfile_080b042aa4e881919ece10c53039d69b&account_id=personal): retrieved lines 1–147; reviewed Decision, practical AI cohort, coverage, Technology decisions, Investment sequence and acceptance gates. 10/11 Python, 8/11 eval, 6/11 RAG, 5/11 ingestion; practical sample not entire market. FastAPI when typed service useful, Django only if justified. One compact source, explicit ACL and fixed dataset.
- [V9 resume comparison](https://chatgpt.com/library?file_id=libfile_99e0f4b7fff88191957fdd8717775926&account_id=personal), Applied AI page 3 (parsed lines 110–174, particularly Knowledge Workspace section); prospective, not for submission. Exact intended claims:
  1. Built Python ingestion pipelines for parsing, chunking, embeddings and hybrid semantic/keyword search in PostgreSQL/pgvector.
  2. Synchronized source permissions and deletions; enforced permission-scoped retrieval before LLM context, returning cited answers or abstaining on insufficient evidence.
  3. Created versioned regression datasets for retrieval recall, answer grounding and access leakage; recorded model traces, latency and token cost.
  Heading also says Cloud-deployed, which is currently untrue and explicitly deferred. Do not edit V9 or present these as achievements.

Owner instructions supersede earlier sequential priority and external deployment/sandbox requirements. No source demands a specific document provider, model, design aesthetic, exact threshold or Python framework. These are proposed here; no prior private-session decisions assumed.

## Product/technical references consulted

- [Glean AI Answers](https://docs.glean.com/user-guide/assistant/ai-answers) and [citations](https://docs.glean.com/user-guide/assistant/glean-chat/glean-chat-citations/glean-citations): permission-filtered answers and passage-level inspection. Our history is more conservative: hide whole answer if any context dependency is no longer permitted/current.
- [NotebookLM product announcement](https://blog.google/innovation-and-ai/products/notebooklm-new-features-availability/): jumping from answer citation to original quote/context; adopt the interaction, not branding or notebook/Studio breadth.
- Drive [sharing](https://developers.google.com/workspace/drive/api/guides/manage-sharing), [changes](https://developers.google.com/workspace/drive/api/guides/manage-changes), [change removal](https://developers.google.com/workspace/drive/api/reference/rest/v3/changes), [API](https://developers.google.com/workspace/drive/api/reference/rest/v3): scope folder, opaque cursor, loss of access vs deletion, export Docs, list/read permissions; never equate indexer permission with requester permission.
- [pgvector](https://github.com/pgvector/pgvector): exact nearest neighbor supported; no ANN needed at v1 corpus size.
- [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and [Qwen2.5-1.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF): local artifact candidates, not downloaded or benchmarked. Verify immutable revisions, file hashes, licensing and hardware smoke before implementation claims.

## Evidence matrix (all pending)

| Target | Priority | Behavior & mechanism | Required artifact | Work |
|---|---|---|---|---|
| V9.1 Python pipelines | Essential | PDF/Docs extraction, immutable versions and page/section chunks, real embedding + pgvector storage | parser golden tests, PG integration, ingestion run, corpus/model manifests | W2/W3 |
| V9.1 hybrid search | Differentiating | scoped FTS + exact cosine, RRF; identical keyword baseline | frozen dataset, SQL EXPLAIN, raw comparison and summary | W3/W5 |
| V9.2 permission synchronization | Essential | authoritative Drive identity/read checks plus conservative mirrored ACL; tombstones, versions and epoch invalidation | two-tenant concurrent sync/revocation/deletion and stale-provider tests | W1/W2/W4 |
| V9.2 grounded answer/abstention | Differentiating | constrained output, cited chunk IDs + spans, evidence UI, abstain when invalid/weak | actual model run and human grounding review; Playwright citation and abstention | W4/W5/W6 |
| V9.3 evaluation | Differentiating | immutable labeled dev/holdout datasets, expected source spans, canaries, regression | dataset hash, per-case records, metrics and failure analysis | W5 |
| V9.3 traces | Essential | trace ID, model/tokenizer/prompt/retriever versions, durations, token counts, local API spend zero | structured redacted traces and run manifest; actual usage vs null | W4/W5 |
| Product delivery | Essential | local Compose, secure config, CI, backup/restore, accessible UI | candidate commit/checks, screen captures, walkthrough, runbook | W6/W7/W8 |
| Cloud-deployed | Deferred | intended container host only | actual deploy smoke if later authorized; not currently claimable | external |
| ANN, reranker, multi-provider, agents | Optional/out of scope | no distinct required evidence | only revisit on measured failure/owner scope decision | none |

Unverified: provider integration with real accounts, model answer quality, actual token counts, performance, WCAG compliance, deployment; no implementation has begun. Token cost locally is zero billed API expenditure, not a measured energy cost or proof of hosted token pricing; V9 wording must be qualified if no hosted cost evidence.
