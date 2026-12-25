from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.schemas.common import InputModel

ExpoPushToken = Annotated[
    str, StringConstraints(pattern=r"^Expo(nent)?PushToken\[[^\[\]\s]+\]$", max_length=200)
]


class DeviceIn(InputModel):
    expo_push_token: ExpoPushToken
    platform: Literal["ios", "android"]


class DeviceRemove(InputModel):
    expo_push_token: ExpoPushToken


class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    platform: str
    last_seen_at: datetime
