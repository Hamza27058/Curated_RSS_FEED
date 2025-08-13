from fastapi import APIRouter
from app.v1.endpoints import feeds   # <- new path

api_router = APIRouter()
api_router.include_router(feeds.router, prefix="/feeds")