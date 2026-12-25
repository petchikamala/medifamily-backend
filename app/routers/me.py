from fastapi import APIRouter
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.security import CurrentUser, LoggedInUser
from app.db.session import DbSession
from app.models import Profile
from app.schemas.profile import ProfileOut, ProfileUpdate
from app.services.storage import check_own_path

router = APIRouter(prefix="/me", tags=["profile"])


def get_or_create_profile(db: Session, user: CurrentUser) -> Profile:
    """A database trigger creates the profile at signup. This covers users it missed."""
    profile = db.get(Profile, user.id)
    if profile is None:
        # "Do nothing" covers two first requests that arrive at the same moment.
        new_profile = insert(Profile).values(
            id=user.id, email=user.email, full_name=user.name, photo_path=user.photo_url
        )
        db.execute(new_profile.on_conflict_do_nothing())
        db.commit()
        profile = db.get_one(Profile, user.id)
    return profile


@router.get("", response_model=ProfileOut)
def read_me(user: LoggedInUser, db: DbSession) -> Profile:
    return get_or_create_profile(db, user)


@router.patch("", response_model=ProfileOut)
def update_me(changes: ProfileUpdate, user: LoggedInUser, db: DbSession) -> Profile:
    check_own_path(changes.photo_path, user)
    profile = get_or_create_profile(db, user)
    # exclude_unset keeps only the fields the app actually sent.
    for field, value in changes.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    db.commit()
    return profile
