# Engineering interview preparation

## A 60-second explanation

Knowledge Workspace is a local-first, permission-aware document question-answering application. I built a Python ingestion and synchronization pipeline that extracts PDF and Docs text, versions and chunks it, generates MiniLM embeddings and stores vectors in PostgreSQL/pgvector. Retrieval combines FTS and exact cosine with reciprocal rank fusion, filtering by current document permissions before the model sees anything. A local Qwen model selects exact supporting extracts or abstains; the server validates citations and rechecks all context dependencies before answers are released and whenever history is read. A React workspace makes evidence inspectable. The engineering challenge was balancing retrieval quality, answerability and security without adding unnecessary infrastructure.

## Walk through the code, not just the architecture

| Interview topic | Principal code |
| --- | --- |
| API request to durable answer | server/main.py: questions, job, answer, citation; server/jobs.py: enqueue, claim, stage, finish; server/answers.py: run_question, persist |
| Ingestion and current versions | server/ingest.py: extract, chunks; server/extract_isolated.py; server/sync.py: sync; server/migrations/versions/0001_initial.py |
| Real provider vs simulator | server/drive.py: full_snapshot, incremental_snapshot, direct_acl, verify_reader; server/drive_runtime.py: refresh_snapshot, reader_scope; server/seed.py: seed, mutate |
| Session, tenant and permission gates | server/access.py: actor, fresh, ELIGIBLE; server/db.py: tx; server/migrations/versions/0002_operations.py; server/oauth.py and server/provision.py (external verification deferred) |
| Hybrid retrieval | server/retrieval.py: rank, vector_literal, bounded_context |
| Local model and citations | server/model.py: Embedding, Generator, evidence_spans, map_compact, validate_output; server/answers.py: context_current, citation_detail |
| UI and behavior | web/src/App.tsx, api.ts, styles.css; web/tests/workspace.spec.ts |
| Experiments and evidence | eval/datasets/v1.json, v2.json; eval/run.py, quality_gate.py, api_smoke.py; evidence/verified/50506661142-results.zip |

## Important questions and defensible answers

**Why hybrid retrieval?** FTS gives a strong exact-term baseline; vector cosine captures paraphrases. Use RRF rather than combining incompatible raw scores. Same identity, corpus and candidate budget for both variants. Final 20-case holdout: document Recall@5 92.86% to 100%, MRR 0.9286 to 0.9643. This is small synthetic data, not a generalizable improvement claim.

**How do permissions work?** Session-derived tenant and reader identity; shared SQL eligibility checks current version and both ACL views. Production Drive adapter code uses a separate reader credential and live verification before candidate text access. RLS is additional tenant defense, not a substitute for reader ACLs. Revocation before context or before release is exercised using deterministic barriers. History checks every context dependency, not just displayed citations. Actual external Drive and instantaneous revocation are not claimed.

**What if generation is wrong?** First attempt requested raw chunk IDs and quotations; the small model failed. Compact evidence IDs improved format but the model cited irrelevant text and answered absent policies. The final extractive contract validates exact source membership and allows an empty result. On identical 12-case development inputs, Qwen2.5 1.5B achieved 66.7% citation relevance and 25% abstention; Qwen3 4B achieved 100% on both, with higher latency. Only the latter passed the gate and ran the new 20-case holdout. Exact text support does not prove semantic grounding; independent human review remains necessary.

**How do you handle a worker crash or simultaneous requests?** A PostgreSQL queue claims jobs with FOR UPDATE SKIP LOCKED; leases expire and each claim increments a fence. Each publish validates the active lease/fence. Enqueue serializes per tenant and uses idempotency keys and payload hashes. Source epochs and version checks prevent a stale result from becoming current. There is no claim of exactly-once model execution; stale writes are fenced.

**Why not a vector service, reranker, agents or orchestration framework?** The approved single-source corpus and retrieval experiment did not need them. PostgreSQL already stores source versions, permissions and jobs, and exact search is understandable and reproducible. One bounded model call is easier to test than a chain of agents. Scale testing would determine if an ANN index or additional infrastructure is justified.

**What is actually tested?** Real PG migrations, 20 Python tests, 2 frontend tests, 2 Playwright workflows with doubles, non-superuser tenant RLS probe, mocked Drive protocol plus PG integration, real embedding/index and CPU model evaluation. Selected model: 14/14 answerable and 6/6 abstention, 14/14 relevant and exact citations on the final synthetic holdout; zero observed canaries on that set; p95 generation 20.95 s, real API smoke 22.57 s. Distinguish the separate UI and model verification runs.

**What would you improve before production?** Independent human semantic/label review; more genuinely independent corpus/question families; test the complete restricted runtime role, OAuth callback and real Drive scope; profile the 100-document/2k-chunk target; recovery/restore rehearsal; immutable image pinning, rate limits and private model transport under intended GCP/Vercel/Supabase deployment. Do not claim these are done.

## Evidence-backed résumé language

Use the measured scope and qualified wording in [evidence.md](evidence.md). Avoid claiming a deployed service, production traffic, independently certified grounding, a universal zero-leak guarantee, or measured hosted inference costs. Be ready to show the actual raw comparison and one failed development case, not just the successful final table.
