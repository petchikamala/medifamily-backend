import uuid
from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, Identity, Index, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class SosAlert(Base):
    """An SOS that a user sent. It keeps the details as they were at that moment."""

    __tablename__ = "sos_alerts"
    __table_args__ = (
        Index("sos_alerts_user_id_created_at_idx", "user_id", text("created_at DESC")),
        Index("sos_alerts_resolved_by_idx", "resolved_by"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    # Who sent it.
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("auth.users.id", ondelete="CASCADE"))
    sender_name: Mapped[str]
    phone: Mapped[str | None]
    blood_group: Mapped[str | None]
    existing_diseases: Mapped[str] = mapped_column(server_default=text("''"))
    message: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Empty while the alert is active.
    resolved_at: Mapped[datetime | None]
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("auth.users.id", ondelete="SET NULL")
    )

    recipients: Mapped[list["SosRecipient"]] = relationship(
        order_by="SosRecipient.name", passive_deletes=True
    )


class SosRecipient(Base):
    """Someone who was alerted."""

    __tablename__ = "sos_recipients"
    __table_args__ = (Index("sos_recipients_user_id_idx", "user_id"),)

    alert_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("sos_alerts.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("auth.users.id", ondelete="CASCADE"), primary_key=True
    )
    name: Mapped[str]
    # What the sender is to this person, such as "Mother".
    sender_relation: Mapped[str]
    # How many of their phones Expo accepted the notification for.
    phones_alerted: Mapped[int] = mapped_column(server_default=text("0"))
