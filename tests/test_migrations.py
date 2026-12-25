from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.db.session import get_engine


def test_every_table_has_row_level_security(database):
    query = text(
        "select relname from pg_class where relnamespace = 'public'::regnamespace "
        "and relkind = 'r' and not relrowsecurity"
    )
    with get_engine().connect() as conn:
        assert conn.scalars(query).all() == []


def test_models_match_migrations(database):
    command.check(Config("alembic.ini"))


def test_first_migration_keeps_tables_that_already_exist(database, user_id):
    """This is the case for the real Supabase project, where the tables came first."""
    with get_engine().begin() as conn:
        conn.execute(text("drop table alembic_version, devices, family_invites, family_links"))
    command.upgrade(Config("alembic.ini"), "head")
    with get_engine().connect() as conn:
        assert conn.scalar(text("select version_num from alembic_version")) == "0002"
        found = conn.scalar(text("select count(*) from profiles where id = :id"), {"id": user_id})
        assert found == 1
