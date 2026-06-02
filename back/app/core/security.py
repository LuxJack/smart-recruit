import base64
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import BusinessError
from app.models import User


bearer_scheme = HTTPBearer(auto_error=False)
BCRYPT_MAX_PASSWORD_BYTES = 72


def _signing_key() -> bytes:
    raw = get_settings().jwt_secret
    try:
        return base64.b64decode(raw, validate=True)
    except Exception:
        return raw.encode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    password_bytes = plain_password.encode("utf-8")
    if len(password_bytes) > BCRYPT_MAX_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(password_bytes, hashed_password.encode("utf-8"))
    except (TypeError, ValueError):
        return False


def hash_password(password: str) -> str:
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > BCRYPT_MAX_PASSWORD_BYTES:
        raise BusinessError("Password cannot be longer than 72 bytes")
    return bcrypt.hashpw(password_bytes, bcrypt.gensalt()).decode("utf-8")


def create_token(user: User, refresh: bool = False) -> str:
    settings = get_settings()
    expires_ms = settings.jwt_refresh_expiration_ms if refresh else settings.jwt_expiration_ms
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": user.username,
        "userId": user.id,
        "iat": now,
        "exp": now + timedelta(milliseconds=expires_ms),
    }
    if refresh:
        payload["type"] = "refresh"
    else:
        payload["role"] = user.role
    return jwt.encode(payload, _signing_key(), algorithm="HS256")


def decode_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, _signing_key(), algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise BusinessError("登录已过期，请重新登录", code=401, status_code=401) from exc
    except jwt.PyJWTError as exc:
        raise BusinessError("无效的认证令牌", code=401, status_code=401) from exc


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None:
        raise BusinessError("未授权访问", code=401, status_code=401)
    claims = decode_token(credentials.credentials)
    user_id = claims.get("userId")
    user = await db.get(User, int(user_id)) if user_id is not None else None
    if user is None:
        raise BusinessError("用户不存在", code=401, status_code=401)
    return user


def require_roles(*roles: str):
    async def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise BusinessError("无权访问该资源", code=403, status_code=403)
        return user

    return dependency


async def find_user_by_username(db: AsyncSession, username: str) -> User | None:
    result = await db.execute(select(User).where(User.username == username))
    return result.scalar_one_or_none()
