from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings
from app.core.database import ensure_schema
from app.core.errors import BusinessError
from app.core.response import api_response

settings = get_settings()

app = FastAPI(title="Smart-Recruit FastAPI Backend", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.on_event("startup")
async def on_startup() -> None:
    await ensure_schema()


@app.get("/actuator/health")
async def health():
    return {"status": "UP"}


@app.exception_handler(BusinessError)
async def business_error_handler(_: Request, exc: BusinessError):
    detail = exc.detail if isinstance(exc.detail, dict) else {"code": exc.status_code, "message": str(exc.detail)}
    return api_response(None, detail["message"], detail["code"], exc.status_code)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError):
    return api_response(None, "参数校验失败", 400, 400)


@app.exception_handler(Exception)
async def exception_handler(_: Request, exc: Exception):
    return api_response(None, f"服务器内部错误: {exc}", 500, 500)
