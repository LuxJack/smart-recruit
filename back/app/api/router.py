from fastapi import APIRouter

from app.api import ai, auth, interview
from app.api.hr import match, positions, resumes

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router)
api_router.include_router(ai.router)
api_router.include_router(positions.router)
api_router.include_router(resumes.router)
api_router.include_router(match.router)
api_router.include_router(interview.router)
