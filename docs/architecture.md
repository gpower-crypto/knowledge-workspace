# Architecture and engineering decisions

## System boundaries

```mermaid
flowchart TD
    Browser["React + TypeScript / TanStack Query"] -->|"same-origin HTTP, session cookie + CSRF"| API["FastAPI API"]
    API -->|"transaction-local tenant scope"| DB[("PostgreSQL 16 + pgvector")]
    API -->|"enqueue / poll"| Jobs["Durable jobs in PostgreSQL"]
    Jobs --> Sync["Sync worker"]
    Jobs --> Ask["Answer worker"]
    Source["Synthetic Drive source or bounded real Drive adapter"] --> Sync
    Source -.->|"live reader verification in Drive mode"| API
    Sync --> Extract["Isolated parser + token chunks"]
    Extract --> Embed["MiniLM 384d"]
    Embed --> DB
    Ask -->|"eligible FTS + cosine / RRF"| DB
    Ask --> Embed
    Ask -->|"authorized numbered passages"| LLM["Private llama.cpp / Qwen3 4B"]
    LLM --> Check["Exact extract + citation validation"]
    Check -->|"recheck epoch, session, ACL and version"| DB
```

The browser never talks directly to the source, database or model. The API and separate sync/ask workers use PostgreSQL for durable state, not an in-memory queue. The local model service listens only on loopback. One tenant maps to one bounded Drive folder; no multi-provider, arbitrary web search, OCR, multi-turn memory or autonomous tools.

## Ingestion and synchronization

```mermaid
flowchart LR
    Poll["Full scan / opaque change cursor"] --> Observe["Canonical metadata, content and ACL"]
    Observe --> Fence["Source row + leased job fence"]
    Fence --> Cache["Observation cache + cursor"]
    Cache --> Index["Parse / chunk / embed outside write transaction"]
    Index --> Guard["Compare version, ACL generation and lease"]
    Guard --> Activate["Atomically flip current version"]
    Fence --> Tomb["Tombstone / quarantine / invalidate"]
    Tomb --> Hide["Suppress old content and answers"]
```

- A change cursor is distinct from a document version and from a source freshness epoch. Full scans and change processing are bounded; ambiguous ACLs quarantine content. Source health fails closed on provider error. Source polling is scheduled every 30 s when due; verified lease is 60 s. Real external races cannot be eliminated by a local cache.
- PDF text extraction is isolated and bounded (10 MiB/100 pages, normalized text limit); Docs text is split by section. Tokenizer offsets produce 220-token chunks with 32-token overlap. Content hash, provider version and parser/embedding revision identify immutable index versions. A version is activated only after embedding succeeds and the original source observation/fence remains current.
- ACL/tombstone changes apply before indexing. Revalidation checks both mirrored ACL and authoritative local source observation. In Drive mode the indexer credential is separate from each pre-enrolled reader credential, with live metadata/read checks before candidate chunks are loaded. Real Google accounts have not been exercised.

## Request, answer and revocation

```mermaid
sequenceDiagram
    participant U as Workspace
    participant A as API
    participant D as PostgreSQL
    participant W as Answer worker
    participant L as Local model
    U->>A: POST /questions + idempotency key
    A->>D: authorize session / source; enqueue
    A-->>U: 202 + job ID
    W->>D: claim lease and fence
    W->>D: retrieve only eligible current chunks
    W->>D: recheck session, epoch, ACL and versions
    W->>L: numbered authorized evidence
    L-->>W: exact extracts with span IDs or abstention
    W->>W: validate extract and citation membership
    W->>D: recheck access; persist answer + all context dependencies
    U->>A: poll job / open answer and citations
    A->>D: revalidate dependencies again
    A-->>U: answer, abstained or unavailable
```

All protected endpoints use session-derived identity; clients cannot set tenant or role. DB transaction-local tenant settings and FORCE RLS on protected document/version/chunk/answer/dependency/trace tables provide defense in depth. Composite tenant keys guard joins; application authorization is still required. The integrated non-superuser RLS probe passed; the full browser run used a test database owner, not the production role.

Retrieval runs English FTS and exact cosine similarity over eligible current rows. The vector branch discards cosine scores below 0.30. RRF uses k=60, top 20 from each branch, final top 5 with at most two chunks per document. The answer contract emits short exact text extracts and one corresponding server-reconstructed citation per extract, or an empty list. The server rejects non-verbatim or unknown/duplicate span IDs. This ensures exact backing text, not proof of semantic relevance; answerability is model-dependent and evaluated separately. Context is character/span bounded; a strict verified model-token budget remains an improvement.

Every context document/version/ACL generation is a dependency, not just the documents cited. A source epoch change between retrieval and release blocks the answer; history, document and citation access recheck source and dependencies. A five-second browser visibility interval hides protected cached data on offline/stale conditions. No persistent browser storage of answer content. No instantaneous cross-system revocation guarantee: checks occur at defined boundaries, and the provider can change after a check.

## Reliability and trade-offs

| Decision | Rationale and limitation |
| --- | --- |
| PostgreSQL queue, SKIP LOCKED, lease + fencing | One transactional system, durable idempotency and stale-worker protection without extra infrastructure. Not a high-throughput distributed scheduler. |
| Exact pgvector + FTS rather than ANN | Transparent and sufficient for the small corpus; hybrid improved measured recall and ranking. Larger workloads need separate benchmarks. |
| Separate sync and ask workers | Slow CPU generation does not starve source polling. Bounded retries and health heartbeat; stale/degraded source blocks reads. |
| Extractive answers and model comparison | Exact support is mechanically checkable; small model still answered irrelevant questions. 4B chosen by development gates, sacrificing latency. No hidden cloud fallback. |
| Conservative direct ACLs | Prefer denial over overgranting unsupported group/link/domain/inheritance semantics. Live reader checks add external latency and do not make source checks atomic. |
| Local simulator + injected Drive responses | Reproducible revocation, deletion and fault tests without external secrets; not equivalent to real-account verification. |

See [Drive implementation](drive-implementation.md), [verification evidence](evidence.md), [local operations](local-execution.md) and [deferred hosting](hosting-direction.md).
