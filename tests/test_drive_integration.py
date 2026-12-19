"""Real PostgreSQL + injected remote Drive authority, no external accounts."""
from contextlib import contextmanager
from dataclasses import replace
import uuid
import pytest
from fastapi import HTTPException
from tests.test_integration import world
pytestmark=pytest.mark.integration

def test_remote_scope_before_sql_and_snapshot_revoke(world,monkeypatch):
    from server import drive_runtime,access,sync as synchronizer
    from server.db import tx,execute,one
    from server.jobs import enqueue,claim
    from server.retrieval import rank
    from tests.doubles import StubEmbedding
    t=world("northstar")
    # Convert only this synthetic fixture tenant to an injected Drive test.
    with tx(t) as c:
        execute(c,"UPDATE source SET provider_kind='drive',remote_cursor='old' WHERE tenant_id=:t",t=t)
        execute(c,"UPDATE member SET provider_sub='fixture-'||username WHERE tenant_id=:t",t=t)
    seen=[]
    class Reader:
        def verify_reader(self,folder,file,version):
            seen.append(file)
            return "denied" if file=="expense" else "allowed_current"
    @contextmanager
    def reader(c,tenant,principal,expected):
        assert tenant==t and str(principal)==world("mina") and expected=="mina"
        yield Reader()
    monkeypatch.setattr(drive_runtime,"open_drive",reader)
    with tx(t) as c:
        ids=drive_runtime.reader_scope(c,t,"mina")
        expense=one(c,"SELECT id FROM document WHERE tenant_id=:t AND provider_id='expense'",t=t)["id"]
        assert str(expense) not in ids and "expense" in seen
        assert "finance" not in seen
        matches=rank(c,t,"mina","reimbursement deadline receipt",StubEmbedding().embed(["reimbursement deadline receipt"])[0])
        assert all(str(x["document_id"])!=str(expense) for x in matches)
    class FaultyReader:
        def verify_reader(self,*args): return "unavailable"
    @contextmanager
    def fault_reader(*args): yield FaultyReader()
    monkeypatch.setattr(drive_runtime,"open_drive",fault_reader)
    with tx(t) as c:
        with pytest.raises(HTTPException) as e: drive_runtime.reader_scope(c,t,"mina")
        assert e.value.status_code==503
    # Indexer snapshot must reconcile into the existing durable cache + cursor.
    class Indexer:
        def __init__(self,token): assert token=="indexer-token"
        @staticmethod
        def safe_id(value): return value
        def permission_id(self): return "distinct-indexer"
        def incremental_snapshot(self,folder,cursor):
            assert cursor=="old"
            return {"full":False,"snapshot":([{"file_id":"expense","removed":True}],"new")}
        def close(self): pass
    monkeypatch.setattr(drive_runtime,"get_credential",lambda *args:{"permission":"distinct-indexer","refresh":"fixture"})
    monkeypatch.setattr(drive_runtime,"refresh_access",lambda *args:"indexer-token")
    monkeypatch.setattr(drive_runtime,"Drive",Indexer)
    # Isolated sync job is fenced. Actual remote access uses the injected fake only.
    with tx(t) as c: enqueue(c,t,"sync",None,str(uuid.uuid4()),{"mode":"incremental"})
    j=claim()
    assert str(j["tenant_id"])==t
    assert drive_runtime.refresh_snapshot(j)
    with tx(t) as c:
        assert one(c,"SELECT remote_cursor FROM source WHERE tenant_id=:t",t=t)["remote_cursor"]=="new"
        f=one(c,"SELECT removed,body,acl FROM sim_file WHERE tenant_id=:t AND file_id='expense'",t=t)
        assert f["removed"] and bytes(f["body"])==b"" and f["acl"]==[]
