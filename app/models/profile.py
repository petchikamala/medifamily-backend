import uuid

from sqlalchemy import ForeignKey, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import HealthDetails, Timestamps


class Profile(HealthDetails, Timestamps, Base):
    """App details for a user. The login itself lives in Supabase's auth.users table."""

    __tablename__ = "profiles"

    # Same id as the Supabase user. Deleting that user deletes the profile too.
    id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("auth.users.id", ondelete="CASCADE"), primary_key=True
    )
    full_name: Mapped[str] = mapped_column(server_default=text("''"))
    email: Mapped[str] = mapped_column(server_default=text("''"))
    phone: Mapped[str | None]
    # A path in Supabase Storage, or a full web address after a Google login.
    photo_path: Mapped[str | None]
    reminders_enabled: Mapped[bool] = mapped_column(server_default=text("true"))
    tour_completed: Mapped[bool] = mapped_column(server_default=text("false"))
