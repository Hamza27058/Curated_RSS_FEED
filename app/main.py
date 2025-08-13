from fastapi import FastAPI
from app.api.router import api_router

app = FastAPI(
    title="Curated rss feeds",
    version="1.0.0",
    description="Curated rss feeds",
)

app.include_router(api_router, prefix="/api/v1")