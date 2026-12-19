"""Real PostgreSQL FORCE RLS policy checks with a non-superuser role."""
import pytest
from tests.test_integration import world
pytestmark=pytest.mark.integration
def test_non_superuser_rls_and_transaction_local_scope(world):
    from server.db import tx,one,execute
    north=world("northstar");harbor=world("harbor")
    with tx() as c:
        execute(c,"DO $$ BEGIN IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='kw_rls_probe') THEN CREATE ROLE kw_rls_probe NOLOGIN NOSUPERUSER NOBYPASSRLS; END IF; END $$")
        execute(c,"GRANT USAGE ON SCHEMA public TO kw_rls_probe")
        execute(c,"GRANT SELECT ON document,chunk,document_version,answer,answer_dependency,trace TO kw_rls_probe")
        execute(c,"SET LOCAL ROLE kw_rls_probe")
        assert one(c,"SELECT current_user AS role")["role"]=="kw_rls_probe"
        assert one(c,"SELECT count(*) AS n FROM document")["n"]==0
        execute(c,"SELECT set_config('kw.tenant',:t,true)",t=north)
        assert one(c,"SELECT count(*) AS n FROM document WHERE tenant_id=:t",t=harbor)["n"]==0
        assert one(c,"SELECT count(*) AS n FROM document WHERE tenant_id=:t",t=north)["n"]>0
        assert one(c,"SELECT count(*) AS n FROM chunk WHERE tenant_id=:t",t=harbor)["n"]==0
    with tx() as c:
        execute(c,"SET LOCAL ROLE kw_rls_probe")
        assert one(c,"SELECT count(*) AS n FROM document")["n"]==0
