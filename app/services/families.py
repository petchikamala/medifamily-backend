"""Joining a family member to their own login, and who can see what after that.

Once a member joins, their profile is the only copy of their health details and phone number.
The family list reads them from there. The name, relation and photo stay on the owner's list.
"""

import hashlib
import secrets
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.security import CurrentUser
from app.models import FamilyInvite, FamilyLink, FamilyMember, Profile
from app.schemas.family import FamilyOut, FamilyPerson, InviteOut, InvitePreview
from app.schemas.family_member import FamilyMemberOut
from app.services.family_members import get_own_member
from app.services.profiles import get_or_create_profile

SHARED_FIELDS = (
    "phone",
    "age",
    "height_cm",
    "weight_kg",
    "blood_group",
    "existing_diseases",
)
INVITE_DAYS = 7
# No 0, O, 1, I or L, which are easy to mix up.
CODE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def shared_details(source: Profile | FamilyMember) -> dict:
    return {field: getattr(source, field) for field in SHARED_FIELDS}


def linked_profiles(db: Session, members: Sequence[FamilyMember]) -> dict[int, Profile]:
    """The profiles of the members who have joined, by family member id."""
    query = (
        select(FamilyLink.family_member_id, Profile)
        .join(Profile, Profile.id == FamilyLink.user_id)
        .where(FamilyLink.family_member_id.in_([member.id for member in members]))
    )
    return {member_id: profile for member_id, profile in db.execute(query)}


def members_out(db: Session, members: Sequence[FamilyMember]) -> list[FamilyMemberOut]:
    profiles = linked_profiles(db, members)
    result = []
    for member in members:
        out = FamilyMemberOut.model_validate(member)
        if profile := profiles.get(member.id):
            out = FamilyMemberOut.model_validate(
                {**out.model_dump(), **shared_details(profile), "has_login": True}
            )
        result.append(out)
    return result


# --- Invites ---


def hash_code(code: str) -> str:
    """Ignores spaces, dashes and lower case, because people type codes by hand."""
    cleaned = "".join(letter for letter in code.upper() if letter.isalnum())
    return hashlib.sha256(cleaned.encode()).hexdigest()


def lock_member(db: Session, member_id: int) -> FamilyMember | None:
    """Makes other requests for this member wait until this one is finished."""
    return db.scalar(select(FamilyMember).where(FamilyMember.id == member_id).with_for_update())


def create_invite(db: Session, user: CurrentUser, member_id: int) -> InviteOut:
    member = get_own_member(db, user, member_id)
    if member.relation == "You":
        raise HTTPException(status.HTTP_409_CONFLICT, "You can't invite yourself")
    # Whoever joins sees the owner's name and details, so the owner needs a profile by now.
    get_or_create_profile(db, user)
    lock_member(db, member_id)
    if db.get(FamilyLink, member_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "This person has already joined")

    code = "".join(secrets.choice(CODE_LETTERS) for _ in range(10))
    expires_at = datetime.now(UTC) + timedelta(days=INVITE_DAYS)
    # A new code replaces the old one.
    db.execute(delete(FamilyInvite).where(FamilyInvite.family_member_id == member_id))
    db.add(
        FamilyInvite(family_member_id=member_id, code_hash=hash_code(code), expires_at=expires_at)
    )
    db.commit()
    return InviteOut(code=f"{code[:5]}-{code[5:]}", expires_at=expires_at)


def find_invited_member(db: Session, user: CurrentUser, code: str) -> FamilyMember:
    """Finds who a code is for, and locks that member so the code can't be used twice."""
    invalid = HTTPException(
        status.HTTP_404_NOT_FOUND, "This code is wrong, has expired or was already used"
    )
    query = select(FamilyInvite.family_member_id).where(
        FamilyInvite.code_hash == hash_code(code), FamilyInvite.expires_at > datetime.now(UTC)
    )
    member_id = db.scalar(query)
    if member_id is None:
        raise invalid
    member = lock_member(db, member_id)
    # Look again, because the code may have been used while waiting for the lock.
    if member is None or member.relation == "You" or db.scalar(query) is None:
        raise invalid

    if member.user_id == user.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "This invite is for someone in your family")
    already_joined = select(FamilyLink).where(
        FamilyLink.owner_id == member.user_id, FamilyLink.user_id == user.id
    )
    if db.scalar(already_joined):
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already joined this family")
    return member


def owner_name(db: Session, member: FamilyMember) -> str:
    return db.scalar(select(Profile.full_name).where(Profile.id == member.user_id)) or "Someone"


def preview_invite(db: Session, user: CurrentUser, code: str) -> InvitePreview:
    member = find_invited_member(db, user, code)
    joined = (
        select(FamilyMember.name)
        .join(FamilyLink, FamilyLink.family_member_id == FamilyMember.id)
        .where(FamilyLink.owner_id == member.user_id)
        .order_by(FamilyMember.created_at, FamilyMember.id)
    )
    owner = owner_name(db, member)
    return InvitePreview(
        owner_name=owner,
        member_name=member.name,
        relation=member.relation,
        visible_to=[owner, *db.scalars(joined)],
    )


def accept_invite(db: Session, user: CurrentUser, code: str) -> FamilyOut:
    profile = get_or_create_profile(db, user)
    # One person's requests to join wait for each other, so they can't join a family twice.
    db.refresh(profile, with_for_update=True)
    member = find_invited_member(db, user, code)
    # Fill the blanks in their profile. Anything they entered themselves is kept.
    for field, value in shared_details(member).items():
        if getattr(profile, field) in (None, "") and value not in (None, ""):
            setattr(profile, field, value)
    link = FamilyLink(family_member_id=member.id, owner_id=member.user_id, user_id=user.id)
    db.add(link)
    db.execute(delete(FamilyInvite).where(FamilyInvite.family_member_id == member.id))
    db.commit()
    return family_out(db, user, link)


# --- Families the user has joined ---


def family_out(db: Session, user: CurrentUser, link: FamilyLink) -> FamilyOut:
    owner = db.get_one(Profile, link.owner_id)
    # The owner's details come from their profile, so their "You" row isn't needed.
    query = (
        select(FamilyMember)
        .where(FamilyMember.user_id == link.owner_id, FamilyMember.relation != "You")
        .order_by(FamilyMember.created_at, FamilyMember.id)
    )
    members = db.scalars(query).all()
    profiles = linked_profiles(db, members)
    people = [
        FamilyPerson(
            family_member_id=None,
            name=owner.full_name or "Someone",
            relation=None,
            is_owner=True,
            is_me=False,
            has_login=True,
            **shared_details(owner),
        )
    ]
    for member in members:
        profile = profiles.get(member.id)
        people.append(
            FamilyPerson(
                family_member_id=member.id,
                name=member.name,
                relation=member.relation,
                is_owner=False,
                is_me=profile is not None and profile.id == user.id,
                has_login=profile is not None,
                **shared_details(profile or member),
            )
        )
    return FamilyOut(
        family_member_id=link.family_member_id,
        owner_name=people[0].name,
        joined_at=link.joined_at,
        people=people,
    )


def joined_families(db: Session, user: CurrentUser) -> list[FamilyOut]:
    query = (
        select(FamilyLink)
        .where(FamilyLink.user_id == user.id)
        .order_by(FamilyLink.joined_at, FamilyLink.family_member_id)
    )
    return [family_out(db, user, link) for link in db.scalars(query)]
