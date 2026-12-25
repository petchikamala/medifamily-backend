from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import CurrentUser
from app.models import FamilyMember


def get_own_member(db: Session, user: CurrentUser, member_id: int) -> FamilyMember:
    """Finds a family member, but only if it belongs to the logged-in user."""
    query = select(FamilyMember).where(
        FamilyMember.id == member_id, FamilyMember.user_id == user.id
    )
    member = db.scalar(query)
    if member is None:
        # The same answer for "doesn't exist" and "someone else's", so ids give nothing away.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Family member not found")
    return member
