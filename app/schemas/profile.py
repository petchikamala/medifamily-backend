import uuid
from datetime import datetime

from pydantic import ConfigDict

from app.schemas.common import HealthInput, HealthOutput, Name, Phone, StoragePath


class ProfileOut(HealthOutput):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    photo_path: str | None
    reminders_enabled: bool
    tour_completed: bool
    created_at: datetime
    updated_at: datetime


class ProfileUpdate(HealthInput):
    """Send only the fields you want to change."""

    model_config = ConfigDict(extra="forbid")

    # These can be set to null, which clears them.
    phone: Phone | None = None
    photo_path: StoragePath | None = None

    # These may be left out, but can't be null. The defaults are never saved.
    full_name: Name = ""
    reminders_enabled: bool = True
    tour_completed: bool = False
