"""Separate local worker. Model setup must succeed; no silent fallback."""
import logging
import time
from server.settings import settings
from server.db import tx,execute
from server.jobs import claim,schedule,finish,current
from server.model import Embedding,Generator
from server.sync import sync
from server.answers import run_question
from server.maintenance import cleanup

log=logging.getLogger("kw.worker")
def main(kind=None):
    settings.validate()
    embedding=Embedding()
    # Do not block ingestion if generation configuration/runtime is unavailable.
    class LazyGenerator:
        def generate(self,question,context):
            return Generator().generate(question,context)
    generator=LazyGenerator()
    last_cleanup=0
    while True:
        try:
            with tx() as c:
                execute(c,"INSERT INTO worker_health(id,last_seen) VALUES(:id,now()) ON CONFLICT(id) DO UPDATE SET last_seen=now()",id=kind or "worker")
            if kind in (None,'sync'):
                if time.monotonic()-last_cleanup>300:
                    cleanup(); last_cleanup=time.monotonic()
                schedule()
            j=claim(kind)
            if not j:
                time.sleep(.75); continue
            try:
                if j["kind"]=="sync": sync(j,embedding)
                else: run_question(j,embedding,generator)
            except Exception:
                # No exception string: may contain model output/provider data.
                log.error("job_failed kind=%s id=%s",j["kind"],j["id"])
                with tx(j["tenant_id"]) as c:
                    execute(c,"SELECT tenant_id FROM source WHERE tenant_id=:t FOR UPDATE",t=j["tenant_id"])
                    if current(c,j,True):
                        if j["kind"]=="sync":
                            execute(c,"UPDATE source SET state='degraded',verified_at=NULL,error_code='SYNC_FAILED',epoch=epoch+1 WHERE tenant_id=:t",t=j["tenant_id"])
                        execute(c,"UPDATE job SET payload='{}' WHERE tenant_id=:t AND id=:id AND kind='ask'",t=j["tenant_id"],id=j["id"])
                        finish(c,j,"failed","MODEL_OR_SYNC_UNAVAILABLE")
        except Exception:
            log.error("worker_iteration_failed")
            time.sleep(3)

if __name__=="__main__":
    logging.basicConfig(level=logging.INFO)
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--kind',choices=['sync','ask']);a=p.parse_args()
    main(a.kind)
