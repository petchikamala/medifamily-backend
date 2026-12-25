"""Alembic runs this file for every migration command."""

from logging.config import fileConfig

from alembic import context

import app.models  # noqa: F401  (loads every table)
from app.db.base import Base
from app.db.session import get_engine

if context.config.config_file_name:
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)

if context.is_offline_mode():
    raise SystemExit("Offline mode isn't set up. Run Alembic without --sql.")


def include_object(obj, name, type_, reflected, compare_to) -> bool:
    # Supabase owns the auth schema, so never generate changes for its tables.
    return not (type_ == "table" and obj.schema == "auth")


with get_engine().connect() as connection:
    context.configure(
        connection=connection, target_metadata=Base.metadata, include_object=include_object
    )
    with context.begin_transaction():
        context.run_migrations()
