"""Bounded Drive source, pre-enrolled identities and encrypted credentials."""
from alembic import op
revision="0003"
down_revision="0002"
branch_labels=None
depends_on=None
def upgrade():
    op.execute("ALTER TABLE source ADD COLUMN provider_kind text NOT NULL DEFAULT 'simulator' CHECK(provider_kind IN ('simulator','drive'))")
    op.execute("ALTER TABLE source ADD COLUMN remote_cursor text")
    op.execute("ALTER TABLE member ADD COLUMN provider_sub text UNIQUE")
    op.execute("ALTER TABLE session ADD COLUMN auth_mode text NOT NULL DEFAULT 'local' CHECK(auth_mode IN ('local','google'))")
    op.execute("""CREATE TABLE drive_credential(
      tenant_id uuid REFERENCES tenant(id), principal text NOT NULL, permission_id text NOT NULL,
      ciphertext bytea NOT NULL, updated_at timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY(tenant_id,principal), UNIQUE(tenant_id,permission_id))""")
    op.execute("""CREATE TABLE oauth_flow(
      state_hash text PRIMARY KEY, encrypted_flow bytea NOT NULL,
      expires_at timestamptz NOT NULL)""")
def downgrade():
    op.execute("DROP TABLE oauth_flow")
    op.execute("DROP TABLE drive_credential")
    op.execute("ALTER TABLE session DROP COLUMN auth_mode")
    op.execute("ALTER TABLE member DROP COLUMN provider_sub")
    op.execute("ALTER TABLE source DROP COLUMN remote_cursor")
    op.execute("ALTER TABLE source DROP COLUMN provider_kind")
