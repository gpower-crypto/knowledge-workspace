"""Synthetic fixture source. Explicit CLI, never exposed by normal app."""
import argparse
import json
import uuid
from pathlib import Path
from argon2 import PasswordHasher
from server.db import tx,execute,one
from server.ingest import synthetic_pdf
from server.settings import settings

def uid(value): return str(uuid.uuid5(uuid.NAMESPACE_URL,"knowledge-workspace:"+value))
def seed():
    settings.validate()
    if settings.profile not in {'local','test'}: raise RuntimeError('synthetic seed forbidden in production')
    if not settings.local_password or len(settings.local_password)<12:
        raise RuntimeError("set KW_LOCAL_PASSWORD (at least 12 characters)")
    data=json.loads(Path("eval/datasets/v1.json").read_text())
    with tx() as c:
        for tenant in ("northstar","harbor"):
            execute(c,"INSERT INTO tenant(id,name) VALUES(:id,:name) ON CONFLICT DO NOTHING",id=uid(tenant),name={"northstar":"Northstar Services","harbor":"Harbor Labs"}[tenant])
            execute(c,"INSERT INTO source(tenant_id,folder_id) VALUES(:id,:folder) ON CONFLICT DO NOTHING",id=uid(tenant),folder=tenant+"-folder")
        for u in data["identities"]:
            execute(c,"INSERT INTO member(tenant_id,id,username,display_name,permission_id,role,password_hash) VALUES(:t,:id,:u,:name,:p,:r,:h) ON CONFLICT DO NOTHING",t=uid(u["tenant"]),id=uid(u["id"]),u=u["id"],name=u["id"].title(),p=u["id"],r=u["role"],h=PasswordHasher().hash(settings.local_password))
        for d in data["documents"]:
            content=synthetic_pdf(d["text"]) if d["format"]=="pdf" else d["text"].encode()
            inserted=one(c,"INSERT INTO sim_file(tenant_id,file_id,title,format,body,acl) VALUES(:t,:id,:title,:fmt,:body,:acl) ON CONFLICT DO NOTHING RETURNING file_id",t=uid(d["tenant"]),id=d["id"],title=d["title"],fmt=d["format"],body=content,acl=d["acl"])
            if inserted:
                execute(c,"INSERT INTO sim_change(tenant_id,file_id) VALUES(:t,:id)",t=uid(d["tenant"]),id=d["id"])
    print("Synthetic source seeded; worker will synchronize.")

def mutate(tenant,file_id,revoke=None,delete=False,fault=None,clear_fault=False,replace_text=None):
    if settings.profile not in {"local","test"}:
        raise RuntimeError("simulation not permitted")
    t=uid(tenant)
    with tx(t) as c:
        execute(c,"SELECT tenant_id FROM source WHERE tenant_id=:t FOR UPDATE",t=t)
        if fault:
            execute(c,"INSERT INTO sim_fault(tenant_id,code) VALUES(:t,:code) ON CONFLICT(tenant_id) DO UPDATE SET code=excluded.code",t=t,code=fault)
        elif clear_fault:
            execute(c,"DELETE FROM sim_fault WHERE tenant_id=:t",t=t)
        else:
            if not one(c,"SELECT file_id FROM sim_file WHERE tenant_id=:t AND file_id=:id",t=t,id=file_id):
                raise ValueError("fixture file not found")
            if revoke:
                execute(c,"UPDATE sim_file SET acl=array_remove(acl,:p) WHERE tenant_id=:t AND file_id=:id",t=t,id=file_id,p=revoke)
            if replace_text is not None:
                f=one(c,"SELECT format FROM sim_file WHERE tenant_id=:t AND file_id=:id",t=t,id=file_id)
                body=synthetic_pdf(replace_text) if f['format']=='pdf' else replace_text.encode()
                execute(c,"UPDATE sim_file SET body=:body,version=version+1 WHERE tenant_id=:t AND file_id=:id",t=t,id=file_id,body=body)
            if delete:
                execute(c,"UPDATE sim_file SET removed=true,version=version+1,body=decode('','hex') WHERE tenant_id=:t AND file_id=:id",t=t,id=file_id)
            execute(c,"INSERT INTO sim_change(tenant_id,file_id,removed) VALUES(:t,:id,:removed)",t=t,id=file_id,removed=delete)
        execute(c,"UPDATE source SET epoch=epoch+1,state='stale',verified_at=NULL WHERE tenant_id=:t",t=t)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["seed","mutate"])
    p.add_argument("--tenant",default="northstar")
    p.add_argument("--file",default="finance")
    p.add_argument("--replace-text"); p.add_argument("--revoke"); p.add_argument("--delete",action="store_true"); p.add_argument("--fault"); p.add_argument("--clear-fault",action="store_true")
    a=p.parse_args()
    if a.action=="seed": seed()
    else: mutate(a.tenant,a.file,a.revoke,a.delete,a.fault,a.clear_fault,a.replace_text)
