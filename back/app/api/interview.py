from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.errors import BusinessError
from app.core.response import api_response, page_response
from app.core.security import require_roles
from app.models import InterviewRecord, Position, User
from app.schemas.interview import GenerateQuestionsRequest
from app.services.interview import generate_questions as build_questions
from app.services.serializers import interview_dict

router = APIRouter(prefix="/interview", tags=["interview"])


@router.post("/generate")
async def generate_questions(
    request: GenerateQuestionsRequest,
    user: User = Depends(require_roles("INTERVIEWER")),
    db: AsyncSession = Depends(get_db),
):
    position = await db.get(Position, request.position_id) if request.position_id else None
    if request.position_id and (position is None or position.deleted):
        raise BusinessError("Position does not exist", code=404, status_code=404)

    difficulty = request.difficulty or "MIDDLE"
    question_type = request.question_type or "MIXED"
    include_answers = request.include_answers if request.include_answers is not None else True
    questions = await build_questions(
        skills=request.skills or [],
        difficulty=difficulty,
        count=request.count or 5,
        question_type=question_type,
        include_answers=include_answers,
        position=position,
        business_domain=request.business_domain,
        user=user,
    )
    record = InterviewRecord(
        position_id=position.id if position else None,
        user_id=user.id,
        difficulty=difficulty,
        question_type=question_type,
        questions=questions,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return api_response(interview_dict(record, position), "Questions generated successfully")


@router.post("/generate/position/{position_id}")
async def generate_by_position(
    position_id: int,
    difficulty: str | None = Query(None),
    count: int = Query(5),
    user: User = Depends(require_roles("INTERVIEWER")),
    db: AsyncSession = Depends(get_db),
):
    position = await db.get(Position, position_id)
    if position is None or position.deleted:
        raise BusinessError("Position does not exist", code=404, status_code=404)

    normalized_difficulty = difficulty or "MIDDLE"
    questions = await build_questions(
        skills=position.skills or [],
        difficulty=normalized_difficulty,
        count=count,
        question_type="MIXED",
        include_answers=True,
        position=position,
        user=user,
    )
    record = InterviewRecord(
        position_id=position.id,
        user_id=user.id,
        difficulty=normalized_difficulty,
        question_type="MIXED",
        questions=questions,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return api_response(interview_dict(record, position), "Questions generated successfully")


@router.post("/generate/skills")
async def generate_by_skills(
    skills: list[str] = Body(...),
    difficulty: str | None = Query(None),
    count: int = Query(5),
    user: User = Depends(require_roles("INTERVIEWER")),
    db: AsyncSession = Depends(get_db),
):
    normalized_difficulty = difficulty or "MIDDLE"
    questions = await build_questions(
        skills=skills,
        difficulty=normalized_difficulty,
        count=count,
        question_type="TECHNICAL",
        include_answers=True,
        user=user,
    )
    record = InterviewRecord(
        user_id=user.id,
        difficulty=normalized_difficulty,
        question_type="TECHNICAL",
        questions=questions,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return api_response(interview_dict(record), "Questions generated successfully")


@router.get("/records")
async def list_records(
    page: int = Query(0, ge=0),
    size: int = Query(10, ge=1),
    user: User = Depends(require_roles("INTERVIEWER")),
    db: AsyncSession = Depends(get_db),
):
    total = await db.scalar(select(func.count()).select_from(InterviewRecord).where(InterviewRecord.user_id == user.id))
    result = await db.execute(
        select(InterviewRecord)
        .where(InterviewRecord.user_id == user.id)
        .order_by(desc(InterviewRecord.created_at))
        .offset(page * size)
        .limit(size)
    )
    items = [await _record_payload(db, record) for record in result.scalars().all()]
    return api_response(page_response(items, int(total or 0), page, size))


@router.get("/records/{record_id}")
async def get_record(record_id: int, _: User = Depends(require_roles("INTERVIEWER")), db: AsyncSession = Depends(get_db)):
    record = await db.get(InterviewRecord, record_id)
    if record is None:
        raise BusinessError("Interview record does not exist", code=404, status_code=404)
    return api_response(await _record_payload(db, record))


@router.delete("/records/{record_id}")
async def delete_record(record_id: int, user: User = Depends(require_roles("INTERVIEWER")), db: AsyncSession = Depends(get_db)):
    record = await db.get(InterviewRecord, record_id)
    if record is None or record.user_id != user.id:
        raise BusinessError("Interview record does not exist", code=404, status_code=404)
    await db.delete(record)
    await db.commit()
    return api_response(None, "Interview record deleted successfully")


async def _record_payload(db: AsyncSession, record: InterviewRecord) -> dict:
    position = await db.get(Position, record.position_id) if record.position_id else None
    return interview_dict(record, position)
