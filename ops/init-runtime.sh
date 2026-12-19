#!/bin/sh
# Run only on a new local Postgres container. Password passed via env, never printed.
set -eu
: "${KW_APP_DB_PASSWORD:?Set runtime password}"
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set=app_password="$KW_APP_DB_PASSWORD" <<'SQL'
CREATE ROLE kw_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT PASSWORD :'app_password';
GRANT CONNECT ON DATABASE kw TO kw_app;
GRANT USAGE ON SCHEMA public TO kw_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT,INSERT,UPDATE,DELETE ON TABLES TO kw_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE,SELECT ON SEQUENCES TO kw_app;
SQL
