"""Details of the user's health files.

The app sends the file itself straight to Supabase Storage, then saves its details here.
"""

from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import CurrentUser, LoggedInUser
from app.db.session import DbSession
from app.models import Upload
from app.schemas.upload import UploadCreate, UploadOut, UploadUpdate
from app.services.family_members import get_own_member
from app.services.storage import check_own_path

router = APIRouter(prefix="/uploads", tags=["uploads"])

UploadId = Annotated[int, Path(ge=1, le=2**63 - 1)]


def get_own_upload(db: Session, user: CurrentUser, upload_id: int) -> Upload:
    upload = db.scalar(select(Upload).where(Upload.id == upload_id, Upload.user_id == user.id))
    if upload is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Upload not found")
    return upload


def member_name_for(db: Session, user: CurrentUser, member_id: int | None) -> str:
    """The name is copied onto the upload, so it's still there if the member is deleted."""
    if member_id is None:
        return "Family"
    return get_own_member(db, user, member_id).name


@router.get("", response_model=list[UploadOut])
def list_uploads(
    user: LoggedInUser,
    db: DbSession,
    family_member_id: Annotated[int | None, Query(ge=1, le=2**63 - 1)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> Sequence[Upload]:
    """Newest first."""
    query = select(Upload).where(Upload.user_id == user.id)
    if family_member_id is not None:
        query = query.where(Upload.family_member_id == family_member_id)
    query = query.order_by(Upload.uploaded_at.desc(), Upload.id.desc())
    return db.scalars(query.limit(limit).offset(offset)).all()


@router.post("", response_model=UploadOut, status_code=status.HTTP_201_CREATED)
def create_upload(data: UploadCreate, user: LoggedInUser, db: DbSession) -> Upload:
    check_own_path(data.storage_path, user)
    upload = Upload(
        user_id=user.id,
        member_name=member_name_for(db, user, data.family_member_id),
        **data.model_dump(),
    )
    db.add(upload)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if "uploads_storage_path_key" in str(exc.orig):
            raise HTTPException(
                status.HTTP_409_CONFLICT, "This file has already been saved"
            ) from exc
        raise
    return upload


@router.get("/{upload_id}", response_model=UploadOut)
def read_upload(upload_id: UploadId, user: LoggedInUser, db: DbSession) -> Upload:
    return get_own_upload(db, user, upload_id)


@router.patch("/{upload_id}", response_model=UploadOut)
def update_upload(
    upload_id: UploadId, changes: UploadUpdate, user: LoggedInUser, db: DbSession
) -> Upload:
    upload = get_own_upload(db, user, upload_id)
    new_values = changes.model_dump(exclude_unset=True)
    if "family_member_id" in new_values:
        upload.member_name = member_name_for(db, user, new_values["family_member_id"])
    for field, value in new_values.items():
        setattr(upload, field, value)
    db.commit()
    return upload


@router.delete("/{upload_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_upload(upload_id: UploadId, user: LoggedInUser, db: DbSession) -> None:
    """Deletes the details only. The app deletes the file from Supabase Storage."""
    db.delete(get_own_upload(db, user, upload_id))
    db.commit()
