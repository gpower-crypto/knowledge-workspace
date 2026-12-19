# Repository working rules

Knowledge Workspace is an independently developed, bounded permission-aware document assistant. Preserve single-provider scope and local-first operation. Design and bounded implementation were approved on December 19, 2026; see docs/approval.md. Final portfolio handoff does not authorize new features, paid inference, real account configuration, cloud provisioning, public visibility or merge.

Preserve tenant/reader authorization before retrieval, pre-context and pre-release revalidation, exact citation validation and all-context history dependencies. Use synthetic fixtures only; never commit real credentials, private source text or model weights. Keep security tests separate from real-model quality measurements. Preserve negative evaluation runs and thresholds; do not tune on observed holdouts without a genuinely new frozen set.

Use README.md and docs/local-execution.md for current commands, docs/evidence.md for actual results, docs/acceptance.md for review status. Independent review must identify the exact candidate SHA and actual checks. No self-approval or merge.
