from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.security import CurrentUser
from app.models import Profile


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
