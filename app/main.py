"""The FastAPI app (like app.js in Express)."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.routers import devices, families, family_members, health, me, sos, uploads

app = FastAPI(title="MediFamily API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Says what is wrong, without repeating the value (which may not be valid JSON)."""
    errors = [{key: error[key] for key in ("type", "loc", "msg")} for error in exc.errors()]
    return JSONResponse({"detail": errors}, status.HTTP_422_UNPROCESSABLE_CONTENT)


@app.exception_handler(IntegrityError)
def deleted_account(request: Request, exc: IntegrityError) -> JSONResponse:
    """A user's login token still works for up to an hour after they are deleted."""
    constraint = exc.orig.diag.constraint_name or ""
    if constraint == "profiles_id_fkey" or constraint.endswith("_user_id_fkey"):
        return JSONResponse(
            {"detail": "This account no longer exists"}, status.HTTP_401_UNAUTHORIZED
        )
    raise exc


app.include_router(health.router)
app.include_router(me.router, prefix="/api/v1")
app.include_router(family_members.router, prefix="/api/v1")
app.include_router(families.router, prefix="/api/v1")
app.include_router(uploads.router, prefix="/api/v1")
app.include_router(devices.router, prefix="/api/v1")
app.include_router(sos.router, prefix="/api/v1")
