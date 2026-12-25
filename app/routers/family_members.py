from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import LoggedInUser
from app.db.session import DbSession
from app.models import FamilyMember
from app.schemas.family_member import FamilyMemberCreate, FamilyMemberOut, FamilyMemberUpdate
from app.services.family_members import get_own_member
from app.services.storage import check_own_path

router = APIRouter(prefix="/family-members", tags=["family members"])

MemberId = Annotated[int, Path(ge=1, le=2**63 - 1)]


def save(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if "family_members_one_primary_per_user_idx" in str(exc.orig):
            raise HTTPException(
                status.HTTP_409_CONFLICT, 'You already have a family member marked "You"'
            ) from exc
        raise


@router.get("", response_model=list[FamilyMemberOut])
def list_members(user: LoggedInUser, db: DbSession) -> Sequence[FamilyMember]:
    query = (
        select(FamilyMember)
        .where(FamilyMember.user_id == user.id)
        .order_by(FamilyMember.created_at, FamilyMember.id)
    )
    return db.scalars(query).all()


@router.post("", response_model=FamilyMemberOut, status_code=status.HTTP_201_CREATED)
def create_member(data: FamilyMemberCreate, user: LoggedInUser, db: DbSession) -> FamilyMember:
    check_own_path(data.photo_path, user)
    member = FamilyMember(user_id=user.id, **data.model_dump())
    db.add(member)
    save(db)
    return member


@router.get("/{member_id}", response_model=FamilyMemberOut)
def read_member(member_id: MemberId, user: LoggedInUser, db: DbSession) -> FamilyMember:
    return get_own_member(db, user, member_id)


@router.patch("/{member_id}", response_model=FamilyMemberOut)
def update_member(
    member_id: MemberId, changes: FamilyMemberUpdate, user: LoggedInUser, db: DbSession
) -> FamilyMember:
    member = get_own_member(db, user, member_id)
    new_values = changes.model_dump(exclude_unset=True)
    check_own_path(new_values.get("photo_path"), user)
    if member.relation == "You" and new_values.get("relation", "You") != "You":
        raise HTTPException(status.HTTP_409_CONFLICT, "You can't change your own relation")
    for field, value in new_values.items():
        setattr(member, field, value)
    save(db)
    return member


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_member(member_id: MemberId, user: LoggedInUser, db: DbSession) -> None:
    """The member's uploads are kept, but no longer linked to anyone."""
    member = get_own_member(db, user, member_id)
    if member.relation == "You":
        raise HTTPException(status.HTTP_409_CONFLICT, "You can't delete yourself")
    db.delete(member)
    db.commit()
