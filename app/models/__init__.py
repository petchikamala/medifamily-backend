"""Database tables (like Mongoose models). Import each new model here for Alembic."""

from app.models.profile import Profile

__all__ = ["Profile"]
