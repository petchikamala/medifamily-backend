import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class ProfileOut(BaseModel):
    id: uuid.UUID
    email: str | None
    name: str | None
    phone: str | None
    reminders_enabled: bool
    has_seen_tour: bool
    created_at: datetime


class ProfileUpdate(BaseModel):
    """Send only the fields you want to change."""

    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, Field(min_length=1, max_length=100)] | None = None
    phone: Annotated[str, Field(max_length=20)] | None = None
    # Not "| None": these may be left out, but can't be set to null.
    reminders_enabled: bool = False
    has_seen_tour: bool = False
