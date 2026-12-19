# Local operations

Use [local execution](local-execution.md) for actual commands and [walkthrough](walkthrough.md) for source changes and outage simulation. Local development is loopback-only with a synthetic provider. The source admin can retry synchronization; model unavailability or provider failure is surfaced as failed/unavailable work, without a hosted fallback.

Health: /health/live checks process; /health/ready checks the database and recent worker heartbeat. Inspect API and worker logs without enabling access logging of sensitive requests. Check source status separately; worker heartbeat is not proof of provider or inference availability. Model smoke is explicit.

For recovery before a production release: stop the workers; back up the database using pg_dump to protected storage; restore into a separate isolated instance; invalidate sessions and source verification; force full synchronization before serving; verify version and ACL boundaries and compare results. This is an unrehearsed recovery procedure, not verified backup/restore evidence. Do not delete a volume to fix a migration or reset shared data. Local synthetic mutation is permanent until an intentional fixture reset in an isolated database.

Retention cleanup runs in the sync worker. The implementation logically invalidates stale answers, removes tombstoned document versions and expires old answers/traces/jobs and superseded versions on configured intervals. Review retained source bytes, provider token storage and backups before production.

Real external Drive provisioning, secure network transport, cloud capacity and backup policy remain deferred. See [Drive boundary](drive-implementation.md), [hosting direction](hosting-direction.md) and [acceptance](acceptance.md).
