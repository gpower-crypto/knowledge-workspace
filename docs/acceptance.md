# Portfolio acceptance and independent review

Portfolio handoff is prepared for inspection and review, not a production release. The exact runtime code checkpoint and CI links are recorded in [evidence.md](evidence.md). Acceptance thresholds have not been waived; external configuration and deployment remain outside portfolio completion.

| Area | Evidence / disposition |
| --- | --- |
| A1 setup/build | Real PG migrations, dependency resolution, frozen npm lock, Python compile, tests and React build passed. CPU model/runtime hashes pinned. Fresh local Compose walkthrough, full immutable dependency/image lock and migration upgrade rehearsal not independently verified. |
| A2 authorization | Real PG two-tenant/direct-ID and session/CSRF boundaries, explicit non-superuser tenant RLS probe passed. Complete restricted-role application journey, rate-limit and all expiry cases not certified. |
| A3 source sync | Simulator, injected Drive reader denial/failure, paging, snapshot deletion/cursor and selected fault/recovery tests passed. Not exhaustive lease/crash/out-of-order tests or actual Google account verification. |
| A4 ingestion | Real PDF/Docs synthetic fixtures indexed with actual embeddings and pgvector; parser unit tests. Full malformed/oversize stress and repeatability checks incomplete. |
| A5 retrieval | Actual FTS/cosine/RRF comparison on frozen synthetic corpora, final automatic metrics passed. Document-level relevance only; scale/EXPLAIN artifact remains incomplete. |
| A6 access/canaries | Real PG deterministic tenant isolation, revoke before context/release, deletion, fault recovery and invalid citation tests passed; no observed canaries in final model cases. Not an exhaustive security guarantee. |
| A7 answer quality | Real local CPU model and final 20-case automatic quality gate passed; human semantic grounding and independent label review pending. |
| A8 browser | 2 API-connected deterministic Playwright journeys passed; screenshots, targeted axe and keyboard/mobile evidence. Not full WCAG audit or complete browser matrix. |
| A9 performance | Actual small-corpus retrieval/model latency and tokens recorded. Planned 100-doc/2k-chunk workload and parallel load not executed. |
| A10 operations | Health, fenced jobs, source failure/retention and role schema implemented; backup/restore and full deployment rehearsal pending. External account/infrastructure not provisioned. |
| A11 independent review | Pending; no independent reviewer approval recorded. No self-approval, merge or visibility change. |
| A12 handoff | README, screenshots, walkthrough, local setup, architecture, interview and retained verification evidence completed. |

## Independent reviewer checklist

Review the full candidate diff against main and identify the exact reviewed SHA. Reproduce local demo and isolated test commands; inspect the real model manifests, dataset freeze, raw per-case results and both failed/successful model comparisons. Assess question-to-evidence semantic grounding on the final holdout independently of automatic atom/citation metrics. Specifically inspect q12's purchase threshold context as well as abstentions, prompt injection, source revalidation, ACL/epoch race boundaries, OAuth separation and retention. Record findings, checks and any material blockers on the pull request. The implementation author must not self-certify that review.

Merge and repository publication require explicit authorization. Remaining production-specific checks must not be represented as complete.
