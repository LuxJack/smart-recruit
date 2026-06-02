from app.schemas.common import CamelModel


class LoginRequest(CamelModel):
    username: str
    password: str


class RegisterRequest(CamelModel):
    username: str
    password: str
    email: str | None = None
    role: str


class UserInfo(CamelModel):
    id: int
    username: str
    email: str | None = None
    role: str
    preferred_model: str | None = "aliyun"


class AuthResponse(CamelModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int
    user: UserInfo
