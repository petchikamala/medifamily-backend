"""Columns that more than one table has."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import FetchedValue, Numeric, func, text
from sqlalchemy.orm import Mapped, mapped_column


class HealthDetails:
    age: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    height_cm: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    blood_group: Mapped[str | None]
    existing_diseases: Mapped[str] = mapped_column(server_default=text("''"))


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # A database trigger sets this on every update.
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), server_onupdate=FetchedValue()
    )
