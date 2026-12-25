"""Shapes for invites, and for families that the user has joined."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field

from app.schemas.common import HealthOutput, InputModel


class InviteOut(BaseModel):
    code: str
    expires_at: datetime


class InviteCode(InputModel):
    code: Annotated[str, Field(min_length=1, max_length=20)]


class InvitePreview(BaseModel):
    """What someone sees before they join, so they can decide."""

    owner_name: str
    member_name: str
    relation: str
    # Everyone who will be able to see their details.
    visible_to: list[str]


class FamilyPerson(HealthOutput):
    # Empty for the owner, who isn't in their own list.
    family_member_id: int | None
    name: str
    # What they are to the owner, such as "Mother". Empty for the owner.
    relation: str | None
    phone: str | None
    is_owner: bool
    is_me: bool
    has_login: bool


class FamilyOut(BaseModel):
    """A family that the logged-in user joined with an invite."""

    # The user's own entry in that family. Use it to leave.
    family_member_id: int
    owner_name: str
    joined_at: datetime
    people: list[FamilyPerson]
