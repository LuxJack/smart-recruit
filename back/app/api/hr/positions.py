from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.errors import BusinessError
from app.core.response import api_response, page_response
from app.core.security import require_roles
from app.models import Position, User
from app.schemas.position import PositionCreateRequest, PositionUpdateRequest
from app.services.serializers import position_dict

router = APIRouter(prefix="/hr/positions", tags=["positions"])


@router.get("/all")
async def all_positions(_: User = Depends(require_roles("HR", "INTERVIEWER")), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Position).where(Position.deleted.is_(False)).order_by(Position.created_at.desc()))
    return api_response([position_dict(item) for item in result.scalars().all()])


@router.get("")
async def list_positions(
    page: int = Query(0, ge=0),
    size: int = Query(10, ge=1),
    keyword: str | None = None,
    _: User = Depends(require_roles("HR", "INTERVIEWER")),
    db: AsyncSession = Depends(get_db),
):
    conditions = [Position.deleted.is_(False)]
    if keyword:
        like = f"%{keyword}%"
        conditions.append(or_(Position.title.ilike(like), Position.company.ilike(like), Position.requirements.ilike(like)))
    total = await db.scalar(select(func.count()).select_from(Position).where(*conditions))
    result = await db.execute(
        select(Position).where(*conditions).order_by(Position.created_at.desc()).offset(page * size).limit(size)
    )
    items = [position_dict(item) for item in result.scalars().all()]
    return api_response(page_response(items, int(total or 0), page, size))


@router.post("")
async def create_position(
    request: PositionCreateRequest,
    user: User = Depends(require_roles("HR")),
    db: AsyncSession = Depends(get_db),
):
    position = Position(**request.model_dump(), created_by=user.id, deleted=False)
    db.add(position)
    await db.commit()
    await db.refresh(position)
    return api_response(position_dict(position), "岗位创建成功")


@router.get("/{position_id}")
async def get_position(
    position_id: int,
    _: User = Depends(require_roles("HR", "INTERVIEWER")),
    db: AsyncSession = Depends(get_db),
):
    position = await db.get(Position, position_id)
    if position is None or position.deleted:
        raise BusinessError("岗位不存在", code=404, status_code=404)
    return api_response(position_dict(position))


@router.put("/{position_id}")
async def update_position(
    position_id: int,
    request: PositionUpdateRequest,
    _: User = Depends(require_roles("HR")),
    db: AsyncSession = Depends(get_db),
):
    position = await db.get(Position, position_id)
    if position is None or position.deleted:
        raise BusinessError("岗位不存在", code=404, status_code=404)
    for key, value in request.model_dump(exclude_unset=True).items():
        setattr(position, key, value)
    await db.commit()
    await db.refresh(position)
    return api_response(position_dict(position), "岗位更新成功")


@router.delete("/{position_id}")
async def delete_position(
    position_id: int,
    _: User = Depends(require_roles("HR")),
    db: AsyncSession = Depends(get_db),
):
    position = await db.get(Position, position_id)
    if position is None or position.deleted:
        raise BusinessError("岗位不存在", code=404, status_code=404)
    position.deleted = True
    await db.commit()
    return api_response(None, "岗位删除成功")
