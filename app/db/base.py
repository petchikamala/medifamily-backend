from datetime import datetime

from sqlalchemy import Column, DateTime, Table, Text, Uuid
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Every table model inherits from this, so Alembic can find them all."""

    # Which Postgres type to use for each Python type.
    type_annotation_map = {str: Text, datetime: DateTime(timezone=True)}


# Supabase creates and manages this table. It's listed here only so we can link to it.
Table("users", Base.metadata, Column("id", Uuid, primary_key=True), schema="auth")
