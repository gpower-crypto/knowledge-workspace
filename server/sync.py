"""Local provider synchronization; mirror state and versioned indexes."""
import uuid
from server.db import tx,one,rows,execute
from server.jobs import current,stage,finish
from server.ingest import chunks,digest
from server.extract_isolated import extract_bounded
from server.retrieval import vector_literal
from server.settings import settings
from server.drive_runtime import refresh_snapshot

def uid(t,key): return str(uuid.uuid5(uuid.NAMESPACE_URL,f"kw:{t}:{key}"))

def sync(j,embedding):
    t=j["tenant_id"]
    if settings.provider=="drive" and not refresh_snapshot(j): return
    if not stage(j,"reconciling"): return
    with tx(t) as c:
        s=one(c,"SELECT *,last_full_at IS NULL OR last_full_at<now()-interval '1 hour' AS full_due FROM source WHERE tenant_id=:t FOR UPDATE",t=t)
        if not current(c,j,True): return
        fault=one(c,"SELECT code FROM sim_fault WHERE tenant_id=:t",t=t)
        if fault and fault["code"]!="INVALID_CURSOR":
            execute(c,"UPDATE source SET state='degraded',error_code='PROVIDER_UNAVAILABLE',verified_at=NULL,epoch=epoch+1 WHERE tenant_id=:t",t=t)
            finish(c,j,"failed","PROVIDER_UNAVAILABLE")
            return
        full=s["full_due"] or j["payload"].get("mode")=="full" or bool(fault)
        if fault: execute(c,"DELETE FROM sim_fault WHERE tenant_id=:t",t=t)
        head=one(c,"SELECT coalesce(max(seq),0) AS head FROM sim_change WHERE tenant_id=:t",t=t)["head"]
        full=full or head<s["cursor"]
        files=rows(c,"""SELECT file_id,title,format,version,acl,removed,unsupported_acl
          FROM sim_file WHERE tenant_id=:t AND (:full OR file_id IN
          (SELECT file_id FROM sim_change WHERE tenant_id=:t AND seq>:cursor AND seq<=:head))
          ORDER BY file_id LIMIT 101""",t=t,full=bool(full),cursor=s["cursor"],head=head)
        if len(files)>100:
            execute(c,"UPDATE source SET state='degraded',error_code='SOURCE_LIMIT',verified_at=NULL,epoch=epoch+1 WHERE tenant_id=:t",t=t)
            finish(c,j,"failed","SOURCE_LIMIT")
            return
        if full:
            execute(c,"""UPDATE document d SET state='tombstoned',current_version_id=NULL,acl='{}',acl_generation=acl_generation+1
              WHERE tenant_id=:t AND NOT EXISTS (SELECT 1 FROM sim_file f WHERE f.tenant_id=:t AND f.file_id=d.provider_id)""",t=t)
        changed=False
        for f in files:
            old=one(c,"SELECT * FROM document WHERE tenant_id=:t AND provider_id=:id",t=t,id=f["file_id"])
            d=uid(t,"doc:"+f["file_id"])
            state="tombstoned" if f["removed"] else ("quarantined" if f["unsupported_acl"] or f["format"] not in {"pdf","google_doc"} else "indexing")
            same=old and old["provider_version"]==f["version"] and old["title"]==f["title"] and old["format"]==f["format"]
            if state=="indexing" and same and old["state"]=="ready": state="ready"
            acl=sorted(set(f["acl"])) if state in {"indexing","ready"} else []
            generation=(old["acl_generation"] if old else 0)+(1 if not old or sorted(old["acl"])!=acl or old["state"]!=state or not same else 0)
            changed=changed or not old or generation!=old["acl_generation"]
            execute(c,"""INSERT INTO document(tenant_id,id,provider_id,title,format,provider_version,acl_generation,state,acl,current_version_id)
              VALUES(:t,:id,:provider,:title,:fmt,:version,:generation,:state,:acl,:current)
              ON CONFLICT(tenant_id,provider_id) DO UPDATE SET title=excluded.title,format=excluded.format,
              provider_version=excluded.provider_version,acl_generation=excluded.acl_generation,state=excluded.state,
              acl=excluded.acl,current_version_id=excluded.current_version_id""",t=t,id=d,provider=f["file_id"],title=f["title"],fmt=f["format"],version=f["version"],generation=generation,state=state,acl=acl,current=old["current_version_id"] if state=="ready" else None)
        execute(c,"""UPDATE source SET state='healthy',cursor=:cursor,verified_at=now(),last_success_at=now(),
          error_code=NULL,last_full_at=CASE WHEN :full THEN now() ELSE last_full_at END,epoch=epoch+:bump WHERE tenant_id=:t""",t=t,cursor=head,bump=int(changed),full=bool(full))
        todo=rows(c,"""SELECT d.id,d.provider_id,d.provider_version,d.acl_generation,d.format,f.body
          FROM document d JOIN sim_file f ON (f.tenant_id,f.file_id)=(d.tenant_id,d.provider_id)
          WHERE d.tenant_id=:t AND d.state='indexing' AND NOT f.removed ORDER BY d.id""",t=t)
    for d in todo:
        if not stage(j,"indexing"): return
        try:
            spans=chunks(extract_bounded(bytes(d["body"]),d["format"]),embedding.tokenizer)
            vectors=embedding.embed([x["body"] for x in spans])
            if len(spans)!=len(vectors): raise ValueError("EMBEDDING_COUNT")
        except (ValueError,UnicodeError):
            with tx(t) as c:
                execute(c,"SELECT tenant_id FROM source WHERE tenant_id=:t FOR UPDATE",t=t)
                if not current(c,j,True): return
                execute(c,"UPDATE document SET state='quarantined',current_version_id=NULL WHERE tenant_id=:t AND id=:id AND provider_version=:v AND acl_generation=:g",t=t,id=d["id"],v=d["provider_version"],g=d["acl_generation"])
                execute(c,"UPDATE source SET epoch=epoch+1 WHERE tenant_id=:t",t=t)
            continue
        rev="ingest-v1:"+settings.embed_revision
        h=digest(bytes(d["body"])); v=uid(t,f"version:{d['id']}:{d['provider_version']}:{h}:{rev}")
        with tx(t) as c:
            execute(c,"SELECT tenant_id FROM source WHERE tenant_id=:t FOR UPDATE",t=t)
            if not current(c,j,True): return
            ok=one(c,"""SELECT d.id FROM document d JOIN sim_file f ON (f.tenant_id,f.file_id)=(d.tenant_id,d.provider_id)
              WHERE d.tenant_id=:t AND d.id=:id AND d.state='indexing' AND d.provider_version=:v AND d.acl_generation=:g
              AND f.version=:v AND NOT f.removed AND NOT f.unsupported_acl AND f.acl @> d.acl AND d.acl @> f.acl
              AND NOT EXISTS(SELECT 1 FROM sim_fault WHERE tenant_id=:t)""",t=t,id=d["id"],v=d["provider_version"],g=d["acl_generation"])
            if not ok: continue
            execute(c,"""INSERT INTO document_version(tenant_id,id,document_id,provider_version,digest,config_revision)
              VALUES(:t,:id,:d,:v,:h,:r) ON CONFLICT DO NOTHING""",t=t,id=v,d=d["id"],v=d["provider_version"],h=h,r=rev)
            for i,(span,vec) in enumerate(zip(spans,vectors)):
                execute(c,"""INSERT INTO chunk(tenant_id,id,version_id,ordinal,location_label,start_offset,end_offset,body,embedding)
                  VALUES(:t,:id,:v,:i,:label,:a,:b,:body,CAST(:vec AS vector)) ON CONFLICT DO NOTHING""",
                  t=t,id=uid(t,f"chunk:{v}:{i}"),v=v,i=i,label=span["label"],a=span["start"],b=span["end"],body=span["body"],vec=vector_literal(vec))
            execute(c,"UPDATE document SET state='ready',current_version_id=:v WHERE tenant_id=:t AND id=:id",t=t,v=v,id=d["id"])
            execute(c,"UPDATE source SET epoch=epoch+1 WHERE tenant_id=:t",t=t)
    with tx(t) as c:
        execute(c,"SELECT tenant_id FROM source WHERE tenant_id=:t FOR UPDATE",t=t)
        if not current(c,j,True): return
        # Immediate logical invalidation; physically erase removed content and affected answers.
        execute(c,"""UPDATE answer a SET state='unavailable',question='',claims='[]',reason='ACCESS_OR_SOURCE_CHANGED'
          WHERE a.tenant_id=:t AND EXISTS (SELECT 1 FROM answer_dependency dep
          LEFT JOIN document d ON (d.tenant_id,d.id)=(dep.tenant_id,dep.document_id)
          LEFT JOIN member m ON (m.tenant_id,m.id)=(a.tenant_id,a.user_id)
          WHERE dep.tenant_id=:t AND dep.answer_id=a.id AND
          (d.id IS NULL OR d.state<>'ready' OR d.current_version_id IS DISTINCT FROM dep.version_id
          OR NOT coalesce(m.permission_id=ANY(d.acl),false)))""",t=t)
        execute(c,"""DELETE FROM document_version v USING document d
          WHERE v.tenant_id=:t AND d.tenant_id=v.tenant_id AND d.id=v.document_id
          AND d.state='tombstoned'""",t=t)
        finish(c,j,"succeeded")
