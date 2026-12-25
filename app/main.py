"""The FastAPI app (like app.js in Express)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.routers import family_members, health, me, uploads

app = FastAPI(title="MediFamily API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(me.router, prefix="/api/v1")
app.include_router(family_members.router, prefix="/api/v1")
app.include_router(uploads.router, prefix="/api/v1")
