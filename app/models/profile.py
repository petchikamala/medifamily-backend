import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Table, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

# Supabase creates and manages this table. It's listed here only so we can link to it.
Table("users", Base.metadata, Column("id", Uuid, primary_key=True), schema="auth")


class Profile(Base):
    """App details for a user. The login itself lives in Supabase's auth.users table."""

    __tablename__ = "profiles"

    # Same id as the Supabase user. Deleting that user deletes the profile too.
    id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("auth.users.id", ondelete="CASCADE"), primary_key=True
    )
    name: Mapped[str | None]
    phone: Mapped[str | None]
    reminders_enabled: Mapped[bool] = mapped_column(server_default=text("false"))
    has_seen_tour: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
