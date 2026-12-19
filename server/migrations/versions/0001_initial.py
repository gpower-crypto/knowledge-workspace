"""Initial schema; sole migration chain owner: integration."""
from alembic import op
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    statements = [
    "CREATE EXTENSION IF NOT EXISTS vector",
    """CREATE TABLE tenant(id uuid PRIMARY KEY, name text NOT NULL)""",
    """CREATE TABLE member(tenant_id uuid REFERENCES tenant(id), id uuid, username text UNIQUE NOT NULL,
        display_name text NOT NULL, permission_id text NOT NULL, role text NOT NULL CHECK(role IN ('reader','source_admin')),
        password_hash text NOT NULL, active boolean NOT NULL DEFAULT true,
        PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,permission_id))""",
    """CREATE TABLE session(id text PRIMARY KEY, tenant_id uuid NOT NULL, user_id uuid NOT NULL, csrf text NOT NULL,
        expires_at timestamptz NOT NULL, FOREIGN KEY(tenant_id,user_id) REFERENCES member(tenant_id,id))""",
    """CREATE TABLE source(tenant_id uuid PRIMARY KEY REFERENCES tenant(id), folder_id text NOT NULL,
        state text NOT NULL DEFAULT 'stale' CHECK(state IN ('stale','syncing','healthy','degraded')),
        epoch bigint NOT NULL DEFAULT 0, cursor bigint NOT NULL DEFAULT 0, verified_at timestamptz,
        last_success_at timestamptz, error_code text)""",
    """CREATE TABLE sim_file(tenant_id uuid REFERENCES tenant(id), file_id text, title text NOT NULL, format text NOT NULL,
        version bigint NOT NULL DEFAULT 1, body bytea NOT NULL, acl text[] NOT NULL, removed boolean NOT NULL DEFAULT false,
        unsupported_acl boolean NOT NULL DEFAULT false, PRIMARY KEY(tenant_id,file_id))""",
    """CREATE TABLE sim_change(seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, tenant_id uuid REFERENCES tenant(id),
        file_id text NOT NULL, removed boolean NOT NULL DEFAULT false)""",
    """CREATE TABLE sim_fault(tenant_id uuid PRIMARY KEY REFERENCES tenant(id), code text NOT NULL)""",
    """CREATE TABLE document(tenant_id uuid REFERENCES tenant(id), id uuid, provider_id text NOT NULL, title text NOT NULL,
        format text NOT NULL, provider_version bigint NOT NULL, acl_generation bigint NOT NULL DEFAULT 0,
        state text NOT NULL CHECK(state IN ('indexing','ready','quarantined','tombstoned')),
        acl text[] NOT NULL DEFAULT '{}', current_version_id uuid, PRIMARY KEY(tenant_id,id),
        UNIQUE(tenant_id,provider_id), CHECK(state='ready' OR current_version_id IS NULL))""",
    """CREATE TABLE document_version(tenant_id uuid, id uuid, document_id uuid NOT NULL, provider_version bigint NOT NULL,
        digest text NOT NULL, config_revision text NOT NULL, indexed_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,document_id,id),
        UNIQUE(tenant_id,document_id,provider_version,digest,config_revision),
        FOREIGN KEY(tenant_id,document_id) REFERENCES document(tenant_id,id) ON DELETE CASCADE)""",
    """ALTER TABLE document ADD CONSTRAINT document_current_fk
        FOREIGN KEY(tenant_id,id,current_version_id) REFERENCES document_version(tenant_id,document_id,id) DEFERRABLE""",
    """CREATE TABLE chunk(tenant_id uuid, id uuid, version_id uuid NOT NULL, ordinal int NOT NULL, location_label text NOT NULL,
        start_offset int NOT NULL CHECK(start_offset>=0), end_offset int NOT NULL,
        body text NOT NULL CHECK(length(body)>0), embedding vector(384) NOT NULL,
        search_vector tsvector GENERATED ALWAYS AS (to_tsvector('english',body)) STORED,
        PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,version_id,ordinal),
        FOREIGN KEY(tenant_id,version_id) REFERENCES document_version(tenant_id,id) ON DELETE CASCADE,
        CHECK(end_offset>start_offset))""",
    "CREATE INDEX chunk_search ON chunk USING gin(search_vector)",
    """CREATE TABLE job(tenant_id uuid REFERENCES tenant(id), id uuid, user_id uuid, kind text NOT NULL CHECK(kind IN ('sync','ask')),
        state text NOT NULL CHECK(state IN ('queued','running','succeeded','failed','canceled')),
        stage text, payload jsonb NOT NULL, idem_key text NOT NULL, payload_hash text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
        available_at timestamptz NOT NULL DEFAULT now(), lease_until timestamptz, fence bigint NOT NULL DEFAULT 0,
        attempt int NOT NULL DEFAULT 0,error_code text,
        PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,user_id) REFERENCES member(tenant_id,id),
        UNIQUE(tenant_id,user_id,idem_key))""",
    "CREATE UNIQUE INDEX active_sync ON job(tenant_id) WHERE kind='sync' AND state IN ('queued','running')",
    "CREATE UNIQUE INDEX active_ask ON job(tenant_id,user_id) WHERE kind='ask' AND state IN ('queued','running')",
    """CREATE TABLE answer(tenant_id uuid, id uuid, user_id uuid NOT NULL, question text NOT NULL, state text NOT NULL,
        claims jsonb NOT NULL DEFAULT '[]', reason text, trace_id uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,user_id) REFERENCES member(tenant_id,id),
        FOREIGN KEY(tenant_id,id) REFERENCES job(tenant_id,id) ON DELETE CASCADE)""",
    """CREATE TABLE answer_dependency(tenant_id uuid, answer_id uuid, chunk_id uuid, document_id uuid NOT NULL,
        version_id uuid NOT NULL, acl_generation bigint NOT NULL,
        PRIMARY KEY(tenant_id,answer_id,chunk_id), FOREIGN KEY(tenant_id,answer_id) REFERENCES answer(tenant_id,id) ON DELETE CASCADE)""",
    """CREATE TABLE trace(tenant_id uuid REFERENCES tenant(id), id uuid, data jsonb NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(tenant_id,id))""",
    ]
    for s in statements:
        op.execute(s)
    # Tenant filter is enforced in all service SQL. RLS defense in depth requires separate
    # restricted runtime role; W1/ops owns deployment validation, not claimed here.

def downgrade():
    for name in ("trace","answer_dependency","answer","job","chunk","document_version","document","sim_fault","sim_change","sim_file","source","session","member","tenant"):
        op.execute(f"DROP TABLE IF EXISTS {name} CASCADE")
