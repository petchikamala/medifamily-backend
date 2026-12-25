import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

BloodGroup = Literal["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]


class ProfileOut(BaseModel):
    # Lets FastAPI build this straight from a Profile row.
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    photo_path: str | None
    age: float | None
    height_cm: float | None
    weight_kg: float | None
    blood_group: str | None
    existing_diseases: str
    reminders_enabled: bool
    tour_completed: bool
    created_at: datetime
    updated_at: datetime


class ProfileUpdate(BaseModel):
    """Send only the fields you want to change. The limits match the database's own rules."""

    model_config = ConfigDict(extra="forbid")

    # These can be set to null, which clears them.
    phone: Annotated[str, Field(max_length=20)] | None = None
    age: Annotated[Decimal, Field(gt=0, le=120, decimal_places=1)] | None = None
    height_cm: Annotated[Decimal, Field(ge=30, le=260, decimal_places=1)] | None = None
    weight_kg: Annotated[Decimal, Field(ge=2, le=350, decimal_places=1)] | None = None
    blood_group: BloodGroup | None = None

    # These may be left out, but can't be null. The defaults are never saved.
    full_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ] = ""
    existing_diseases: Annotated[str, Field(max_length=2000)] = ""
    reminders_enabled: bool = True
    tour_completed: bool = False
