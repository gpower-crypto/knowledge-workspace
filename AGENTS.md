# Execution authority

Follow the supplied Knowledge Workspace startup instructions, summarized in docs/evidence.md. This repository alone is in scope. Owner approval of the design is mandatory before coding. No expenditure, hosted inference, real account connection, public service or actual cloud deployment without separate approval. Use synthetic identities/documents only. Never commit credentials, prompts containing source text, raw personal data or real access tokens.

Architect/integration owner maintains shared API schemas, adapter interface, security invariants, fixtures, migrations, dependency lockfiles and generated client. All work orders must record exact base SHA, owned paths, checks and evidence; no edits across another workstream without contract-owner coordination. Branch/worktree per work order when supported; draft PRs with tested checkpoint SHAs. Review consequential contract/security and integrated changes independently; mark review pending if unavailable, no self-merge. Continue approved work without routine approvals. No fabricated checks, agent concurrency, deployment or quality claims.

After approval: establish baseline, lock dependencies/artifact hashes, run local commands defined in runbook, execute docs/acceptance.md dependency graph; report actual results. If external access is missing, continue local work. A failing internally executable acceptance gate is not release completion. Update README with actual commands after implementation.

## Recorded approval
Design approved by owner on 2026-12-19; see [docs/approval.md](docs/approval.md). W0 and full bounded implementation authorized. No self-merge or release approval.
