"""Emergency alerts to the user's family."""

from typing import Annotated

from fastapi import APIRouter, Path, status

from app.core.security import LoggedInUser
from app.db.session import DbSession
from app.schemas.sos import SosIn, SosOut
from app.services import sos

router = APIRouter(prefix="/sos", tags=["sos"])


@router.post("", response_model=SosOut, status_code=status.HTTP_201_CREATED)
def send_alert(data: SosIn, user: LoggedInUser, db: DbSession) -> SosOut:
    """Alerts the phones of everyone in your family who has their own login.

    Start the phone call without waiting for this. If Expo is slow, it can take 20 seconds.
    """
    return sos.send_sos(db, user, data.note)


@router.get("", response_model=list[SosOut])
def list_alerts(user: LoggedInUser, db: DbSession) -> list[SosOut]:
    """The last 50 alerts you sent or received, newest first."""
    return sos.sos_history(db, user)


@router.post("/{alert_id}/resolve", response_model=SosOut)
def resolve_alert(
    alert_id: Annotated[int, Path(ge=1, le=2**63 - 1)], user: LoggedInUser, db: DbSession
) -> SosOut:
    """Marks it as dealt with, for everyone. The sender and anyone alerted can do this."""
    return sos.resolve_sos(db, user, alert_id)
