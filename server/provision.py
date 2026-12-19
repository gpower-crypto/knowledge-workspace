"""Deferred operator-only enrollment CLI; never invoked by CI.
No email-based auto-enrollment. Operator supplies immutable Google subject and
Drive permissionId from an independently verified account enrollment.
"""
import argparse
import getpass
import uuid
from server.db import tx,one,execute
from server.settings import settings
from server.drive import Drive
from server.drive_runtime import refresh_access,store_credential
def main():
    settings.validate()
    if settings.profile!="production": raise SystemExit("explicit production configuration required")
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["source","member","indexer"])
    p.add_argument("--tenant",required=True)
    p.add_argument("--name");p.add_argument("--folder");p.add_argument("--subject");p.add_argument("--permission");p.add_argument("--role",choices=["reader","source_admin"],default="reader")
    a=p.parse_args();t=str(uuid.UUID(a.tenant))
    if a.action=="source":
        if not a.name or not a.folder: raise SystemExit("--name and --folder required")
        Drive.safe_id(a.folder)
        with tx(t) as c:
            execute(c,"INSERT INTO tenant(id,name) VALUES(:id,:name)",id=t,name=a.name)
            execute(c,"INSERT INTO source(tenant_id,folder_id,provider_kind) VALUES(:t,:folder,'drive')",t=t,folder=a.folder)
    elif a.action=="member":
        if not a.name or not a.subject or not a.permission: raise SystemExit("--name, --subject and --permission required")
        with tx(t) as c:
            if not one(c,"SELECT tenant_id FROM source WHERE tenant_id=:t AND provider_kind='drive'",t=t): raise SystemExit("Drive source required")
            if one(c,"SELECT principal FROM drive_credential WHERE tenant_id=:t AND principal='indexer' AND permission_id=:p",t=t,p=a.permission): raise SystemExit("indexer cannot be enrolled as reader")
            id=str(uuid.uuid4())
            execute(c,"""INSERT INTO member(tenant_id,id,username,display_name,permission_id,role,password_hash,provider_sub)
              VALUES(:t,:id,:u,:name,:permission,:role,'disabled',:sub)""",t=t,id=id,u="oidc:"+id,name=a.name,permission=a.permission,role=a.role,sub=a.subject)
    else:
        refresh=getpass.getpass("Indexer refresh token (input hidden): ")
        drive=Drive(refresh_access(refresh))
        try: permission=drive.permission_id()
        finally: drive.close()
        with tx(t) as c:
            if not one(c,"SELECT tenant_id FROM source WHERE tenant_id=:t AND provider_kind='drive'",t=t): raise SystemExit("Drive source required")
            if one(c,"SELECT id FROM member WHERE tenant_id=:t AND permission_id=:p",t=t,p=permission): raise SystemExit("indexer must be separate")
            store_credential(c,t,"indexer",permission,refresh)
            execute(c,"UPDATE source SET state='stale',verified_at=NULL,remote_cursor=NULL,epoch=epoch+1 WHERE tenant_id=:t",t=t)
    print("Enrollment record saved; no credentials printed.")
if __name__=="__main__": main()
