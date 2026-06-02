from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.response import api_response
from app.core.security import get_current_user
from app.models import User
from app.schemas.ai import SwitchModelRequest
from app.services.ai import available_models, current_model, switch_model

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/models")
async def models(user: User = Depends(get_current_user)):
    return api_response(available_models(user.preferred_model))


@router.get("/current")
async def current(user: User = Depends(get_current_user)):
    return api_response(current_model(user))


@router.post("/switch")
async def switch(request: SwitchModelRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return api_response(await switch_model(db, user, request.model_id))
