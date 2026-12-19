from contextlib import contextmanager
from sqlalchemy import create_engine, text
from server.settings import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
@contextmanager
def tx(tenant=None):
    with engine.begin() as c:
        if tenant is not None:
            c.execute(text("SELECT set_config('kw.tenant', :tenant, true)"), {"tenant": str(tenant)})
        yield c

def execute(c, sql, **params):
    return c.execute(text(sql), params)
def one(c, sql, **params):
    return execute(c, sql, **params).mappings().first()
def rows(c, sql, **params):
    return list(execute(c, sql, **params).mappings())
