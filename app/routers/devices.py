"""Phones that can get push notifications."""

from fastapi import APIRouter, status
from sqlalchemy import delete, func
from sqlalchemy.dialects.postgresql import insert

from app.core.security import LoggedInUser
from app.db.session import DbSession
from app.models import Device
from app.schemas.device import DeviceIn, DeviceOut, DeviceRemove

router = APIRouter(prefix="/devices", tags=["devices"])


@router.post("")
def save_device(data: DeviceIn, user: LoggedInUser, db: DbSession) -> DeviceOut:
    """Call this after each login and app start. Saving the same phone again is fine."""
    values = {"user_id": user.id, "platform": data.platform, "last_seen_at": func.now()}
    query = (
        insert(Device)
        .values(expo_push_token=data.expo_push_token, **values)
        # If someone else used this phone before, it now belongs to the new login.
        .on_conflict_do_update(index_elements=[Device.expo_push_token], set_=values)
        .returning(Device)
    )
    # Read it before saving, because a logout at the same moment could remove it right after.
    device = DeviceOut.model_validate(db.scalars(query).one())
    db.commit()
    return device


# The token goes in the body, because its square brackets are awkward in a web address.
@router.post("/remove", status_code=status.HTTP_204_NO_CONTENT)
def remove_device(data: DeviceRemove, user: LoggedInUser, db: DbSession) -> None:
    """Call this just before logging out, so the phone stops getting your notifications."""
    db.execute(
        delete(Device).where(
            Device.expo_push_token == data.expo_push_token, Device.user_id == user.id
        )
    )
    db.commit()
