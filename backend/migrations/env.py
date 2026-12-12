from alembic import context
from backend.app.core.db import engine

with engine().begin() as connection:
    context.configure(connection=connection, transactional_ddl=True)
    with context.begin_transaction():
        context.run_migrations()
