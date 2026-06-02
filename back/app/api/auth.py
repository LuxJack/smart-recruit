from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import BusinessError
from app.core.response import api_response
from app.core.security import (
    create_token,
    decode_token,
    find_user_by_username,
    get_current_user,
    hash_password,
    verify_password,
)
from app.models import User
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services.serializers import user_info

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
async def login(request: LoginRequest, db: AsyncSession = Depends(get_db)):
    user = await find_user_by_username(db, request.username)
    if user is None or not verify_password(request.password, user.password):
        raise BusinessError("用户名或密码错误", code=401, status_code=401)
    return api_response(_auth_payload(user), "登录成功")


@router.post("/register")
async def register(request: RegisterRequest, db: AsyncSession = Depends(get_db)):
    existing = await find_user_by_username(db, request.username)
    if existing:
        raise BusinessError(f"用户名已存在: {request.username}")
    if request.email:
        result = await db.execute(select(User).where(User.email == request.email))
        if result.scalar_one_or_none():
            raise BusinessError(f"邮箱已被使用: {request.email}")
    if request.role not in {"HR", "INTERVIEWER"}:
        raise BusinessError("角色只能是 HR 或 INTERVIEWER")

    user = User(
        username=request.username,
        password=hash_password(request.password),
        email=request.email,
        role=request.role,
        preferred_model="aliyun",
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return api_response(_auth_payload(user), "注册成功")


@router.post("/refresh")
async def refresh_token(refreshToken: str = Query(...), db: AsyncSession = Depends(get_db)):
    claims = decode_token(refreshToken)
    if claims.get("type") != "refresh":
        raise BusinessError("无效的刷新令牌", code=401, status_code=401)
    user = await find_user_by_username(db, claims.get("sub", ""))
    if user is None:
        raise BusinessError("用户不存在", code=401, status_code=401)
    return api_response(_auth_payload(user), "Token 刷新成功")


@router.get("/me")
async def me(user: User = Depends(get_current_user)):
    return api_response(user_info(user))


@router.post("/logout")
async def logout(user: User = Depends(get_current_user)):
    return api_response(None, "登出成功")


def _auth_payload(user: User) -> dict:
    return {
        "accessToken": create_token(user),
        "refreshToken": create_token(user, refresh=True),
        "tokenType": "Bearer",
        "expiresIn": get_settings().jwt_expiration_ms // 1000,
        "user": user_info(user),
    }
