import uuid
from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, Index, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FamilyLink(Base):
    """Joins a family member to their own login. Members without one have no row here.

    This isn't a column on family_members, because Supabase's rules let users change their own
    rows there, and nobody should be able to link someone else without an invite.
    """

    __tablename__ = "family_links"
    __table_args__ = (
        # A person can be in several families, but only once in each.
        UniqueConstraint("owner_id", "user_id"),
        Index("family_links_user_id_idx", "user_id"),
    )

    family_member_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("family_members.id", ondelete="CASCADE"), primary_key=True
    )
    # The user whose family list this is.
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("auth.users.id", ondelete="CASCADE"))
    # The member's own login.
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("auth.users.id", ondelete="CASCADE"))
    joined_at: Mapped[datetime] = mapped_column(server_default=func.now())
