from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Every table model inherits from this, so Alembic can find them all."""
