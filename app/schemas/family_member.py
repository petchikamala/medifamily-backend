import uuid
from datetime import datetime
from typing import Literal

from app.schemas.common import HealthInput, HealthOutput, Name, Phone, StoragePath

Relation = Literal["You", "Mother", "Father", "Child", "Spouse", "Sibling", "Other"]


class FamilyMemberCreate(HealthInput):
    name: Name
    relation: Relation
    phone: Phone | None = None
    photo_path: StoragePath | None = None


class FamilyMemberUpdate(HealthInput):
    """Send only the fields you want to change."""

    phone: Phone | None = None
    photo_path: StoragePath | None = None

    # These may be left out, but can't be null. The defaults are never saved.
    name: Name = ""
    relation: Relation = "Other"


class FamilyMemberOut(HealthOutput):
    id: int
    user_id: uuid.UUID
    name: str
    relation: str
    phone: str | None
    photo_path: str | None
    # True once they join with their own login. Their health details and phone number then come
    # from their own profile.
    has_login: bool = False
    created_at: datetime
    updated_at: datetime
