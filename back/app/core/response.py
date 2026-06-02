from datetime import datetime
from typing import Any

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse


def api_response(data: Any = None, message: str = "success", code: int = 200, status_code: int = 200) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=jsonable_encoder(
            {
                "code": code,
                "message": message,
                "data": data,
                "timestamp": datetime.now().isoformat(),
            }
        ),
    )


def page_response(items: list[dict[str, Any]], total: int, page: int, size: int) -> dict[str, Any]:
    total_pages = (total + size - 1) // size if size > 0 else 0
    return {
        "content": items,
        "totalElements": total,
        "totalPages": total_pages,
        "number": page,
        "size": size,
    }
