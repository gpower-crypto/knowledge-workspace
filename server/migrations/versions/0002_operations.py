"""Synchronization cadence, worker health, tenant data defense in depth."""
from alembic import op
revision="0002"
down_revision="0001"
branch_labels=None
depends_on=None
PROTECTED=("document","document_version","chunk","answer","answer_dependency","trace")
def upgrade():
    op.execute("ALTER TABLE source ADD COLUMN last_full_at timestamptz")
    op.execute("CREATE TABLE worker_health(id text PRIMARY KEY, last_seen timestamptz NOT NULL)")
    # Role setup is separate; a DB superuser bypasses RLS. Runtime must not be superuser.
    for table in PROTECTED:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY tenant_isolation ON {table}
          USING (tenant_id=nullif(current_setting('kw.tenant',true),'')::uuid)
          WITH CHECK (tenant_id=nullif(current_setting('kw.tenant',true),'')::uuid)""")
def downgrade():
    for table in PROTECTED:
        op.execute(f"DROP POLICY tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    op.execute("DROP TABLE worker_health")
    op.execute("ALTER TABLE source DROP COLUMN last_full_at")
