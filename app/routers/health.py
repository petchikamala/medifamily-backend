import logging

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import DbSession

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
def health() -> dict[str, str]:
    """Is the API running?"""
    return {"status": "ok"}


@router.get("/db")
def database_health(db: DbSession) -> dict[str, str]:
    """Can the API reach the Supabase database?"""
    try:
        db.execute(text("select 1"))
    except SQLAlchemyError as exc:
        logger.exception("Database check failed")
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Can't reach the database. Check DATABASE_URL in .env; the terminal has the details.",
        ) from exc
    return {"status": "ok", "database": "connected"}
