import uuid

from sqlalchemy import BigInteger, ForeignKey, Identity, Index, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import HealthDetails, Timestamps


class FamilyMember(HealthDetails, Timestamps, Base):
    """Someone the user looks after. The user's own row has the relation "You"."""

    __tablename__ = "family_members"
    __table_args__ = (
        Index("family_members_user_id_created_at_idx", "user_id", "created_at"),
        Index(
            "family_members_one_primary_per_user_idx",
            "user_id",
            unique=True,
            postgresql_where=text("relation = 'You'"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("auth.users.id", ondelete="CASCADE"))
    name: Mapped[str]
    relation: Mapped[str]
    phone: Mapped[str | None]
    photo_path: Mapped[str | None]
