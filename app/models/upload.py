import uuid
from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, Identity, Index, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Upload(Base):
    """Details of a saved health file. The file itself is in Supabase Storage."""

    __tablename__ = "uploads"
    __table_args__ = (
        Index("uploads_family_member_id_idx", "family_member_id"),
        Index("uploads_user_id_uploaded_at_idx", "user_id", text("uploaded_at DESC")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("auth.users.id", ondelete="CASCADE"))
    family_member_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("family_members.id", ondelete="SET NULL")
    )
    member_name: Mapped[str] = mapped_column(server_default=text("'Family'"))
    file_name: Mapped[str]
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    kind: Mapped[str]
    mime_type: Mapped[str | None]
    storage_bucket: Mapped[str] = mapped_column(server_default=text("'medical-uploads'"))
    storage_path: Mapped[str] = mapped_column(unique=True)
    uploaded_at: Mapped[datetime] = mapped_column(server_default=func.now())
