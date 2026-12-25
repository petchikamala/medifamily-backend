"""Lets AWS Lambda run the app. Lambda calls `handler` for each request, instead of uvicorn."""

from mangum import Mangum

from app.main import app

handler = Mangum(app, lifespan="off")
