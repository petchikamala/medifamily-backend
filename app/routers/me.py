from fastapi import APIRouter
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.security import CurrentUser, LoggedInUser
from app.db.session import DbSession
from app.models import Profile
from app.schemas.profile import ProfileOut, ProfileUpdate

router = APIRouter(prefix="/me", tags=["profile"])


def get_or_create_profile(db: Session, user: CurrentUser) -> Profile:
    """A new Supabase user has no profile yet, so the first request creates one."""
    profile = db.get(Profile, user.id)
    if profile is None:
        # "Do nothing" covers two first requests that arrive at the same moment.
        db.execute(insert(Profile).values(id=user.id).on_conflict_do_nothing())
        db.commit()
        profile = db.get_one(Profile, user.id)
    return profile


def to_response(profile: Profile, user: CurrentUser) -> ProfileOut:
    return ProfileOut(
        id=profile.id,
        email=user.email,
        name=profile.name,
        phone=profile.phone,
        reminders_enabled=profile.reminders_enabled,
        has_seen_tour=profile.has_seen_tour,
        created_at=profile.created_at,
    )


@router.get("")
def read_me(user: LoggedInUser, db: DbSession) -> ProfileOut:
    return to_response(get_or_create_profile(db, user), user)


@router.patch("")
def update_me(changes: ProfileUpdate, user: LoggedInUser, db: DbSession) -> ProfileOut:
    profile = get_or_create_profile(db, user)
    # exclude_unset keeps only the fields the app actually sent.
    for field, value in changes.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    db.commit()
    return to_response(profile, user)
