import os
from alembic import context
from sqlalchemy import create_engine
from server.settings import settings
engine=create_engine(os.getenv("KW_MIGRATION_DATABASE_URL",settings.database_url))
with engine.connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
