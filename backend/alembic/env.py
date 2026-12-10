from sqlalchemy import engine_from_config, pool, text

import app.models  # noqa: F401 - registers tables
from alembic import context
from app.core.config import get_settings
from app.core.db import Base

config = context.config
config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))


def run() -> None:
    engine = engine_from_config(
        config.get_section(config.config_ini_section, {}), prefix="sqlalchemy.", poolclass=pool.NullPool
    )
    with engine.connect() as conn:
        # A migration waiting for a lock fails after 5 s instead of queueing every request behind it; retry the deploy.
        conn.execute(text("SET lock_timeout = '5s'"))
        conn.commit()  # session-level setting; leaves no open transaction, which autocommit_block() needs
        context.configure(connection=conn, target_metadata=Base.metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


run()
