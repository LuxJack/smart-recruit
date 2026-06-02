from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.errors import BusinessError
from app.core.response import api_response, page_response
from app.core.security import require_roles
from app.models import MatchRecord, Position, Resume, User
from app.schemas.match import MatchRequest
from app.services.match import create_match
from app.services.serializers import match_dict

router = APIRouter(prefix="/hr/match", tags=["match"])


@router.post("")
async def match_one(request: MatchRequest, user: User = Depends(require_roles("HR")), db: AsyncSession = Depends(get_db)):
    resume = await db.get(Resume, request.resume_id)
    position = await db.get(Position, request.position_id)
    if resume is None:
        raise BusinessError("简历不存在", code=404, status_code=404)
    if position is None or position.deleted:
        raise BusinessError("岗位不存在或已删除", code=404, status_code=404)
    record = await create_match(db, resume, position, user)
    return api_response(match_dict(record, resume, position), "匹配完成")


@router.post("/resume/{resume_id}/positions")
async def match_resume_to_positions(
    resume_id: int,
    user: User = Depends(require_roles("HR")),
    db: AsyncSession = Depends(get_db),
):
    resume = await db.get(Resume, resume_id)
    if resume is None:
        raise BusinessError("简历不存在", code=404, status_code=404)

    result = await db.execute(select(Position).where(Position.deleted.is_(False)))
    positions = result.scalars().all()
    records: list[tuple[MatchRecord, Resume, Position]] = []
    try:
        for position in positions:
            record = await create_match(db, resume, position, user, commit=False)
            records.append((record, resume, position))
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    payloads = [match_dict(record, resume_item, position) for record, resume_item, position in records]
    return api_response(_sort_by_score(payloads), "匹配完成")


@router.post("/position/{position_id}/resumes")
async def match_position_to_resumes(
    position_id: int,
    user: User = Depends(require_roles("HR")),
    db: AsyncSession = Depends(get_db),
):
    position = await db.get(Position, position_id)
    if position is None or position.deleted:
        raise BusinessError("岗位不存在或已删除", code=404, status_code=404)

    result = await db.execute(select(Resume))
    resumes = result.scalars().all()
    records: list[tuple[MatchRecord, Resume, Position]] = []
    try:
        for resume in resumes:
            record = await create_match(db, resume, position, user, commit=False)
            records.append((record, resume, position))
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    payloads = [match_dict(record, resume, position_item) for record, resume, position_item in records]
    return api_response(_sort_by_score(payloads), "匹配完成")


@router.get("")
async def list_records(
    page: int = Query(0, ge=0),
    size: int = Query(10, ge=1),
    _: User = Depends(require_roles("HR")),
    db: AsyncSession = Depends(get_db),
):
    total = await db.scalar(select(func.count()).select_from(MatchRecord))
    result = await db.execute(select(MatchRecord).order_by(desc(MatchRecord.created_at)).offset(page * size).limit(size))
    items = [await _record_payload(db, record) for record in result.scalars().all()]
    return api_response(page_response(items, int(total or 0), page, size))


@router.get("/{record_id}")
async def get_record(record_id: int, _: User = Depends(require_roles("HR")), db: AsyncSession = Depends(get_db)):
    record = await db.get(MatchRecord, record_id)
    if record is None:
        raise BusinessError("匹配记录不存在", code=404, status_code=404)
    return api_response(await _record_payload(db, record))


@router.get("/resume/{resume_id}/history")
async def resume_history(resume_id: int, _: User = Depends(require_roles("HR")), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(MatchRecord).where(MatchRecord.resume_id == resume_id).order_by(desc(MatchRecord.created_at))
    )
    return api_response([await _record_payload(db, record) for record in result.scalars().all()])


@router.get("/position/{position_id}/history")
async def position_history(position_id: int, _: User = Depends(require_roles("HR")), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(MatchRecord).where(MatchRecord.position_id == position_id).order_by(desc(MatchRecord.created_at))
    )
    return api_response([await _record_payload(db, record) for record in result.scalars().all()])


async def _record_payload(db: AsyncSession, record: MatchRecord) -> dict:
    resume = await db.get(Resume, record.resume_id)
    position = await db.get(Position, record.position_id)
    return match_dict(record, resume, position)


def _sort_by_score(items: list[dict]) -> list[dict]:
    return sorted(items, key=lambda item: float(item.get("finalScore") or 0), reverse=True)
