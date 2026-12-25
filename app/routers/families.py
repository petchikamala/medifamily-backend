"""Invites, and the families that the user has joined with one."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status

from app.core.security import LoggedInUser
from app.db.session import DbSession
from app.models import FamilyLink
from app.schemas.family import FamilyOut, InviteCode, InvitePreview
from app.services import families

router = APIRouter(tags=["families"])


# These are POST, not GET, so that codes don't end up in web addresses and logs.
@router.post("/invites/preview", response_model=InvitePreview)
def preview_invite(data: InviteCode, user: LoggedInUser, db: DbSession) -> InvitePreview:
    """Shows who the invite is from and who will see your details. Changes nothing."""
    return families.preview_invite(db, user, data.code)


@router.post("/invites/accept", response_model=FamilyOut)
def accept_invite(data: InviteCode, user: LoggedInUser, db: DbSession) -> FamilyOut:
    return families.accept_invite(db, user, data.code)


@router.get("/families", response_model=list[FamilyOut])
def list_families(user: LoggedInUser, db: DbSession) -> list[FamilyOut]:
    """Families you joined, with everyone's details. Your own list is /family-members."""
    return families.joined_families(db, user)


@router.delete("/families/{family_member_id}", status_code=status.HTTP_204_NO_CONTENT)
def leave_family(
    family_member_id: Annotated[int, Path(ge=1, le=2**63 - 1)], user: LoggedInUser, db: DbSession
) -> None:
    link = db.get(FamilyLink, family_member_id)
    if link is None or link.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Family not found")
    db.delete(link)
    db.commit()
