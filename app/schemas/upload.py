import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.common import StoragePath

Kind = Literal["Camera", "Photo", "Lab Document", "File"]
FileName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
# The medical-uploads bucket accepts these types, up to 20 MB.
MimeType = Literal["image/jpeg", "image/png", "image/webp", "image/heic", "application/pdf"]
MemberId = Annotated[int, Field(ge=1, le=2**63 - 1)]
MAX_UPLOAD_BYTES = 20 * 1024 * 1024


class UploadCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    storage_path: StoragePath
    file_name: FileName
    size_bytes: Annotated[int, Field(ge=0, le=MAX_UPLOAD_BYTES)]
    kind: Kind
    mime_type: MimeType | None = None
    family_member_id: MemberId | None = None


class UploadUpdate(BaseModel):
    """Send only the fields you want to change. The file itself can't be swapped."""

    model_config = ConfigDict(extra="forbid")

    # Null unlinks the file from a family member.
    family_member_id: MemberId | None = None

    # These may be left out, but can't be null. The defaults are never saved.
    file_name: FileName = ""
    kind: Kind = "File"


class UploadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: uuid.UUID
    family_member_id: int | None
    member_name: str
    file_name: str
    size_bytes: int
    kind: str
    mime_type: str | None
    storage_bucket: str
    storage_path: str
    uploaded_at: datetime
