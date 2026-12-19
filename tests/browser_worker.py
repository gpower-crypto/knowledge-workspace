"""Explicit deterministic browser-test worker; never normal application profile."""
import os
import time
from server.settings import settings
from server.jobs import claim,schedule
from server.db import tx,execute
from server.sync import sync
from server.answers import run_question
from tests.doubles import StubEmbedding,StubGenerator
if settings.profile!="test" or os.getenv("KW_TEST_DATABASE")!="1" or not settings.database_url.endswith("/kw_test"):
    raise SystemExit("isolated test profile and kw_test required")
while True:
    with tx() as c: execute(c,"INSERT INTO worker_health(id,last_seen) VALUES('test-worker',now()) ON CONFLICT(id) DO UPDATE SET last_seen=now()")
    schedule()
    j=claim()
    if not j: time.sleep(.2); continue
    if j["kind"]=="sync": sync(j,StubEmbedding())
    else: run_question(j,StubEmbedding(),StubGenerator())
