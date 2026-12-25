from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

from app.schemas.common import InputModel


class SosIn(InputModel):
    # What is wrong. Left out, the alert asks for emergency medical help.
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""


class SosPerson(BaseModel):
    name: str
    # 0 means no notification went out to them, so call or text them instead.
    phones_alerted: int


class SosOut(BaseModel):
    id: int
    # "outgoing" if you sent it, "incoming" if someone in your family did.
    direction: Literal["outgoing", "incoming"]
    sender_name: str
    # What the sender is to you. Empty on alerts you sent.
    sender_relation: str | None
    phone: str | None
    blood_group: str | None
    existing_diseases: str
    message: str
    created_at: datetime
    status: Literal["active", "resolved"]
    resolved_at: datetime | None
    # Who was alerted. Only the sender sees this, because they may be in several families
    # that don't know each other.
    recipients: list[SosPerson] | None
