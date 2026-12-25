from fastapi import APIRouter

from app.core.security import LoggedInUser
from app.db.session import DbSession
from app.models import Profile
from app.schemas.profile import ProfileOut, ProfileUpdate
from app.services.profiles import get_or_create_profile
from app.services.storage import check_own_path

router = APIRouter(prefix="/me", tags=["profile"])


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
