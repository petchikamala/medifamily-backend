"""The connection to the Supabase Postgres database."""

from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    # pool_pre_ping replaces connections that Supabase closed while they were idle.
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        # prepare_threshold=None turns off prepared statements, which Supabase's
        # transaction pooler (used on AWS Lambda) doesn't support.
        connect_args={"connect_timeout": 10, "prepare_threshold": None},
    )


def get_db() -> Iterator[Session]:
    """Opens a session for one request and closes it afterwards."""
    with Session(get_engine()) as session:
        yield session


DbSession = Annotated[Session, Depends(get_db)]
