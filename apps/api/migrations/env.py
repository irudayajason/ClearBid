import os

from alembic import context
from sqlalchemy import create_engine

url = os.environ["TIP_OWNER_DSN"]     # migration role; the app itself uses TIP_APP_DSN


def run():
    engine = create_engine(url)
    with engine.connect() as conn:
        context.configure(connection=conn, target_metadata=None)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    context.configure(url=url, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    run()
