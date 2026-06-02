from sqlalchemy.ext.asyncio import AsyncSession
import httpx

from app.core.config import get_settings
from app.core.errors import BusinessError
from app.models import User


MODEL_NAMES = {
    "aliyun": "Aliyun DashScope",
    "openai": "OpenAI",
}


def available_models(current: str | None = None) -> list[dict]:
    settings = get_settings()
    enabled_ids: list[str] = []
    if settings.dashscope_api_key:
        enabled_ids.append("aliyun")
    if settings.openai_api_key:
        enabled_ids.append("openai")
    if not enabled_ids:
        enabled_ids.append("aliyun")

    current_id = current or settings.default_model
    return [
        {
            "modelId": model_id,
            "modelName": MODEL_NAMES[model_id],
            "enabled": _is_model_enabled(model_id),
            "current": model_id == current_id,
        }
        for model_id in enabled_ids
    ]


def current_model(user: User | None = None) -> dict:
    model_id = user.preferred_model if user and user.preferred_model else get_settings().default_model
    if model_id not in MODEL_NAMES:
        model_id = "aliyun"
    return {"modelId": model_id, "modelName": MODEL_NAMES[model_id], "enabled": _is_model_enabled(model_id)}


async def switch_model(db: AsyncSession, user: User, model_id: str) -> dict:
    if model_id not in MODEL_NAMES:
        raise BusinessError(f"Unsupported model: {model_id}")
    if not _is_model_enabled(model_id):
        raise BusinessError(f"{MODEL_NAMES[model_id]} is not enabled")
    user.preferred_model = model_id
    await db.commit()
    return {"success": True, "message": "Model switched successfully"}


async def chat(prompt: str, user: User | None = None) -> str:
    return await chat_messages([{"role": "user", "content": prompt}], user)


async def chat_messages(messages: list[dict[str, str]], user: User | None = None) -> str:
    model_id = current_model(user)["modelId"]
    if model_id == "openai":
        return await _openai_chat(messages)
    return await _dashscope_chat(messages)


async def embed(text: str) -> list[float]:
    # Deterministic fallback keeps vector-facing code callable without model credentials.
    seed = sum(ord(ch) for ch in text)
    size = get_settings().milvus_embedding_dimension
    return [((seed + i * 31) % 997) / 997.0 for i in range(size)]


def _is_model_enabled(model_id: str) -> bool:
    settings = get_settings()
    if model_id == "aliyun":
        return bool(settings.dashscope_api_key)
    if model_id == "openai":
        return bool(settings.openai_api_key)
    return False


async def _dashscope_chat(messages: list[dict[str, str]]) -> str:
    settings = get_settings()
    if not settings.dashscope_api_key:
        raise RuntimeError("DashScope API key is not configured")

    payload = {
        "model": "qwen-plus",
        "messages": messages,
        "temperature": 0.2,
    }
    headers = {"Authorization": f"Bearer {settings.dashscope_api_key}"}
    async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=30.0)) as client:
        response = await client.post(
            "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
            json=payload,
            headers=headers,
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]


async def _openai_chat(messages: list[dict[str, str]]) -> str:
    settings = get_settings()
    if not settings.openai_api_key:
        raise RuntimeError("OpenAI API key is not configured")

    payload = {
        "model": "gpt-4o",
        "messages": messages,
        "temperature": 0.2,
    }
    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
    async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=30.0)) as client:
        response = await client.post(
            f"{settings.openai_base_url.rstrip('/')}/chat/completions",
            json=payload,
            headers=headers,
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]
