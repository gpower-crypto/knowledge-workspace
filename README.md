# Knowledge Workspace

Permission-aware document answers with inspectable evidence.

**Status: implementation candidate; release not verified.** Local simulator, API, worker and web client code exist. Nine parser/validator/adapter unit tests passed on hash-matched files; real database, model and browser checks blocked in this execution environment. External production integration is not enabled. See [implementation status](docs/implementation-status.md) and [local execution](docs/local-execution.md).

- [Product & UX](docs/product.md) · [Visual proposals](docs/design/wireframes.svg)
- [Architecture and decisions](docs/architecture.md)
- [Versioned contracts](docs/contracts/v1.md) · [Representative fixtures](docs/contracts/fixtures-v1.json)
- [Evaluation protocol](docs/evaluation.md)
- [Work orders and acceptance](docs/acceptance.md)
- [Delivery and recovery](docs/runbook.md)
- [Source recovery and V9 mapping](docs/evidence.md)

Scope: one Google Drive folder, English text PDFs and Google Docs; local synthetic Drive adapter and local model, with external OAuth configuration and deployment deferred. User-visible answer only after evidence and access checks. No other portfolio repository is a dependency.

Design approval must identify this candidate commit and record approval or requested changes. Owner approval recorded in [docs/approval.md](docs/approval.md). Implementation authorized; independent review remains required.
