"""Retention and logical cleanup, scoped per tenant."""
from server.db import tx,rows,execute
def cleanup():
    with tx() as c:
        tenants=[x["id"] for x in rows(c,"SELECT id FROM tenant")]
    for t in tenants:
        with tx(t) as c:
            execute(c,"SELECT tenant_id FROM source WHERE tenant_id=:t FOR UPDATE",t=t)
            execute(c,"DELETE FROM answer WHERE tenant_id=:t AND created_at<now()-interval '30 days'",t=t)
            execute(c,"DELETE FROM trace WHERE tenant_id=:t AND created_at<now()-interval '30 days'",t=t)
            execute(c,"DELETE FROM job WHERE tenant_id=:t AND state IN ('succeeded','failed','canceled') AND created_at<now()-interval '30 days' AND NOT EXISTS(SELECT 1 FROM answer a WHERE a.tenant_id=:t AND a.id=job.id)",t=t)
            execute(c,"""DELETE FROM document_version v USING document d WHERE v.tenant_id=:t AND d.tenant_id=v.tenant_id
                AND d.id=v.document_id AND d.current_version_id IS DISTINCT FROM v.id AND v.indexed_at<now()-interval '24 hours'""",t=t)
    with tx() as c:
        execute(c,"DELETE FROM session WHERE expires_at<now()")
        execute(c,"DELETE FROM oauth_flow WHERE expires_at<now()")
