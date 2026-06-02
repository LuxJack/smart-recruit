import logging
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import BusinessError
from app.core.response import api_response, page_response
from app.core.security import require_roles
from app.models import MatchRecord, Resume, User
from app.services.ai import embed
from app.services.document import extract_skills_with_ai, parse_upload
from app.services.serializers import resume_dict
from app.services.vector import MilvusVectorStore, VectorDocument

router = APIRouter(prefix="/hr/resumes", tags=["resumes"])
logger = logging.getLogger(__name__)

MAX_RESUME_BYTES = 10 * 1024 * 1024
SUPPORTED_RESUME_SUFFIXES = {".pdf", ".docx", ".txt"}


@router.get("/all")
async def all_resumes(_: User = Depends(require_roles("HR")), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Resume).order_by(Resume.created_at.desc()))
    return api_response([resume_dict(item) for item in result.scalars().all()])


@router.get("")
async def list_resumes(
    page: int = Query(0, ge=0),
    size: int = Query(10, ge=1),
    keyword: str | None = None,
    _: User = Depends(require_roles("HR")),
    db: AsyncSession = Depends(get_db),
):
    conditions = []
    if keyword:
        conditions.append(Resume.file_name.ilike(f"%{keyword}%"))
    total = await db.scalar(select(func.count()).select_from(Resume).where(*conditions))
    result = await db.execute(
        select(Resume).where(*conditions).order_by(Resume.created_at.desc()).offset(page * size).limit(size)
    )
    items = [resume_dict(item) for item in result.scalars().all()]
    return api_response(page_response(items, int(total or 0), page, size))


@router.post("/upload")
async def upload_resume(
    file: UploadFile = File(...),
    user: User = Depends(require_roles("HR")),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename:
        raise BusinessError("文件名不能为空")
    suffix = Path(file.filename).suffix.lower()
    if suffix not in SUPPORTED_RESUME_SUFFIXES:
        raise BusinessError("仅支持 PDF、DOCX 或 TXT 简历文件")
    if getattr(file, "size", None) is not None and file.size > MAX_RESUME_BYTES:
        raise BusinessError("文件大小不能超过 10MB")

    target = Path(get_settings().storage_path) / str(user.id) / f"{uuid4().hex}{suffix}"
    parsed = await parse_upload(file, target, max_bytes=MAX_RESUME_BYTES)
    skills = await extract_skills_with_ai(parsed, user)
    resume = Resume(
        user_id=user.id,
        file_name=file.filename,
        file_path=str(target),
        content=parsed,
        extracted_skills=skills,
    )
    try:
        db.add(resume)
        await db.commit()
        await db.refresh(resume)
    except Exception:
        await db.rollback()
        _delete_resume_file(str(target))
        raise
    await _index_resume(resume)

    return api_response(
        {
            "resumeId": resume.id,
            "fileName": resume.file_name,
            "parsedContent": _truncate(resume.content, 500),
            "extractedSkills": resume.extracted_skills or [],
            "message": "简历上传并解析成功",
        },
        "简历上传成功",
    )


@router.get("/{resume_id}")
async def get_resume(resume_id: int, _: User = Depends(require_roles("HR")), db: AsyncSession = Depends(get_db)):
    resume = await db.get(Resume, resume_id)
    if resume is None:
        raise BusinessError("简历不存在", code=404, status_code=404)
    return api_response(resume_dict(resume))


@router.delete("/{resume_id}")
async def delete_resume(resume_id: int, _: User = Depends(require_roles("HR")), db: AsyncSession = Depends(get_db)):
    resume = await db.get(Resume, resume_id)
    if resume is None:
        raise BusinessError("简历不存在", code=404, status_code=404)
    file_path = resume.file_path

    await db.execute(delete(MatchRecord).where(MatchRecord.resume_id == resume_id))
    await db.delete(resume)
    await db.commit()

    _delete_resume_vector(resume_id)
    _delete_resume_file(file_path)
    return api_response(None, "简历删除成功")


async def _index_resume(resume: Resume) -> None:
    try:
        embedding = await embed(resume.content or "")
        metadata = {
            "resumeId": resume.id,
            "userId": resume.user_id,
            "fileName": resume.file_name,
            "skills": ",".join(resume.extracted_skills or []),
        }
        MilvusVectorStore().add_documents(
            [
                VectorDocument(
                    id=f"resume_{resume.id}",
                    content=resume.content or "",
                    embedding=embedding,
                    metadata=metadata,
                )
            ]
        )
    except Exception as exc:
        logger.warning("Failed to index resume %s: %s", resume.id, exc)


def _delete_resume_vector(resume_id: int) -> None:
    try:
        MilvusVectorStore().delete_document(f"resume_{resume_id}")
    except Exception as exc:
        logger.warning("Failed to delete resume vector %s: %s", resume_id, exc)


def _delete_resume_file(file_path: str | None) -> None:
    if not file_path:
        return
    try:
        Path(file_path).unlink(missing_ok=True)
    except Exception as exc:
        logger.warning("Failed to delete resume file %s: %s", file_path, exc)


def _truncate(content: str | None, max_length: int) -> str:
    value = content or ""
    if len(value) <= max_length:
        return value
    return value[:max_length] + "..."
