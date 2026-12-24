"""Alembic environment: takes the database URL from the application settings."""

from logging.config import fileConfig

from alembic import context

from app import models  # noqa: F401  (registers the tables)
from app.config import get_settings
from app.database import Base, make_engine

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)

# Tests pass their own URL through the config attributes.
url = context.config.attributes.get("url") or get_settings().database_url
engine = make_engine(url)
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
