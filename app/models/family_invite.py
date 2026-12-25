from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FamilyInvite(Base):
    """An invite waiting to be used. Each member has at most one, and using it deletes it."""

    __tablename__ = "family_invites"

    family_member_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("family_members.id", ondelete="CASCADE"), primary_key=True
    )
    # Only a hash is saved, like a password, so the table doesn't reveal working codes.
    code_hash: Mapped[str] = mapped_column(unique=True)
    expires_at: Mapped[datetime]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
