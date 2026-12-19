# Knowledge Workspace

**Find answers in the documents you are allowed to read.**

Knowledge Workspace is a permission-aware document assistant for teams. Ask questions about policies, inspect the exact supporting passages, browse accessible documents, and revisit previous answers. The system abstains when evidence is insufficient and invalidates affected answers when source permissions or document versions change.

Built with Python/FastAPI, PostgreSQL + pgvector, React/TypeScript and entirely local model inference. The runnable portfolio environment uses two synthetic organizations and a stateful Google Drive simulator; a bounded real Drive adapter is implemented but external OAuth/account verification and hosting are deferred.

![Knowledge Workspace: answer and supporting evidence](docs/assets/answer-desktop.png)

*Actual application capture from the API-connected Playwright verification run, using deterministic test-model output. Actual model evaluation is separate.*

## Product walkthrough

1. **Ask:** sign in as Mina and ask “What is the reimbursement deadline?” Inspect the cited passage in the PDF and its location.
2. **Library:** browse the documents available to Mina. Finance-only documents are absent; a separate authorized account can access them.
3. **Abstention:** ask about an absent policy (e.g. employee parking). The verified local model returns no answer when the supporting evidence is missing.
4. **History and source operations:** sign in as Arun, ask about the finance review code, then simulate permission revocation. The application hides the previous answer and its citations; source admins can monitor/retry synchronization.

<img src="docs/assets/evidence-mobile.png" alt="Mobile evidence drawer showing a source passage and highlighted citation" width="300">

[Follow the walkthrough](docs/walkthrough.md) · [View actual model API evidence and evaluation results](docs/evidence.md)

## Engineering at a glance

```mermaid
flowchart LR
    UI["React workspace"] --> API["FastAPI / sessions + authorization"]
    API --> DB[("PostgreSQL + pgvector")]
    API --> Q["Durable job queue"]
    Q --> W["Sync / answer workers"]
    S["Drive simulator / bounded Drive adapter"] --> W
    W --> DB
    W --> M["MiniLM embeddings"]
    W --> L["Local Qwen3 4B inference"]
    DB --> API
```

- **Ingestion:** isolated PDF/text extraction, token-aware chunks, stable document/version IDs and 384-dimensional embeddings.
- **Retrieval:** permission-scoped SQL, PostgreSQL full-text search, exact cosine vector ranking and reciprocal rank fusion. No unrestricted candidate set passed to the model.
- **Answers:** model-selected verbatim extracts, exact citation validation, conservative abstention and version/permission checks both before model context and before release. All context dependencies govern historical visibility.
- **Operations:** leased/fenced jobs, idempotency, incremental and full synchronization, tombstones and fail-closed source freshness. Separate runtime and migration database roles; tenant RLS is defense in depth.

[Architecture, data flow and trade-offs](docs/architecture.md) · [Drive integration boundary](docs/drive-implementation.md)

## Measured results

Recorded on GitHub-hosted Linux CPU runners at application checkpoint `92e64e437ccbb85fcb690476715eeebf276f22a0`, December 19, 2026. All measurements below use the declared synthetic corpus, not production traffic.

| Final frozen holdout (20 questions) | Lexical | Hybrid |
| --- | ---: | ---: |
| Document Recall@5 (14 answerable cases) | 92.86% | **100%** |
| MRR@5 | 0.9286 | **0.9643** |
| Retrieval p95 (including query embedding for hybrid) | 5.17 ms | 24.24 ms |

| Actual Qwen3 4B Q4_K_M inference | Result |
| --- | ---: |
| Answerable questions answered / required atoms covered | 14/14 |
| Unanswerable questions correctly abstained | 6/6 |
| Relevant citations / exact source validity | 14/14 |
| Detected retrieval, raw-model and released-answer canary exposures | 0 on tested cases |
| Generation latency, median / p95 | 18.36 s / 20.95 s |
| Real API question-to-citation smoke | Passed, 22.57 s |

The stronger 4B model was selected after the 1.5B model failed development citation relevance (66.7%) and abstention (25%). Both were tested with the same extractive contract; the 4B model achieved 100% on both development metrics before the final holdout was opened. The smaller-model failures remain in the evidence.

**Integrated verification:** 20 Python tests, 2 frontend tests, 2 Playwright journeys, fresh migrations and TypeScript/Vite production build passed. [Integrated CI](https://github.com/gpower-crypto/knowledge-workspace/actions/runs/50506661135) · [Actual-model CI](https://github.com/gpower-crypto/knowledge-workspace/actions/runs/50506661142) · [Retained raw evaluation ZIP](evidence/verified/50506661142-results.zip).

## Run locally

Use a Linux x86-64 environment (or WSL2), Python 3.12, Node 22, Docker Compose and Bash. The local CPU model requires a few GB of disk/RAM; allow additional headroom for Python and PostgreSQL. No cloud credentials or paid inference are needed.

[Complete reproducible startup](docs/local-execution.md) includes environment generation, pinned model downloads and hashes, migration, seed, inference server, worker/API/web processes, and isolated test setup.

Once configured and the model server is running:

```bash
docker compose up -d --wait db
make migrate
make seed
# Separate terminals, with .env exported and .venv activated:
make api
make worker
make web
```

Open **http://127.0.0.1:5173**. The guide creates the synthetic-only password `local-demo-only-2026`; accounts are `mina` (reader), `arun` (source admin), and `lee` (separate tenant). Never reuse demo credentials externally.

```bash
make test                         # pure tests
make test-security                # isolated kw_test only; see setup
npm test --prefix web
npm run build --prefix web
npm run test:browser --prefix web  # isolated API + deterministic worker
```

## Explore the implementation

| Area | Location |
| --- | --- |
| API, session and permission boundaries | [server/main.py](server/main.py), [server/access.py](server/access.py) |
| Source adapter, synchronization, extraction | [server/drive.py](server/drive.py), [server/drive_runtime.py](server/drive_runtime.py), [server/sync.py](server/sync.py), [server/ingest.py](server/ingest.py) |
| Retrieval, local inference, grounded answers | [server/retrieval.py](server/retrieval.py), [server/model.py](server/model.py), [server/answers.py](server/answers.py) |
| Durable jobs and database migrations | [server/jobs.py](server/jobs.py), [server/migrations](server/migrations) |
| Frontend | [web/src](web/src) |
| Regressions, evaluation and pinned artifacts | [tests](tests), [eval](eval), [models-manifest.json](models-manifest.json) |

[Interview preparation](docs/interview.md) · [Verification and evidence](docs/evidence.md) · [Acceptance and review status](docs/acceptance.md)

## Scope and status

A working local portfolio application with real database, retrieval and inference evidence. Not a production release or deployed service. The 20-case holdout uses author-labeled synthetic facts and document-level citation relevance, not an independently reviewed or statistically representative benchmark. Independent human grounding/security review, real Google OAuth/Drive account validation, expanded scale/recovery testing and deployment remain uncompleted. [Future hosting direction](docs/hosting-direction.md).
