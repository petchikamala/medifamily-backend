from fastapi import HTTPException, status

from app.core.security import CurrentUser


def check_own_path(path: str | None, user: CurrentUser) -> None:
    """Files in Supabase Storage live in a folder named after the user's id."""
    if path is None:
        return
    folder, *rest = path.split("/")
    if folder != str(user.id) or not rest or any(part in ("", ".", "..") for part in rest):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "The file path must be in your own folder"
        )
