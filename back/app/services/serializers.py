from datetime import datetime
from typing import Any

from app.models import InterviewRecord, MatchRecord, Position, Resume, User


def dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def user_info(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "preferredModel": user.preferred_model or "aliyun",
    }


def position_dict(position: Position) -> dict[str, Any]:
    return {
        "id": position.id,
        "title": position.title,
        "company": position.company,
        "salaryRange": position.salary_range,
        "experience": position.experience,
        "education": position.education,
        "location": position.location,
        "responsibilities": position.responsibilities,
        "requirements": position.requirements,
        "skills": position.skills or [],
        "createdAt": dt(position.created_at),
    }


def resume_dict(resume: Resume) -> dict[str, Any]:
    return {
        "id": resume.id,
        "userId": resume.user_id,
        "fileName": resume.file_name,
        "filePath": resume.file_path,
        "content": resume.content,
        "extractedSkills": resume.extracted_skills or [],
        "createdAt": dt(resume.created_at),
    }


def match_dict(record: MatchRecord, resume: Resume | None = None, position: Position | None = None) -> dict[str, Any]:
    matched_skills = record.matched_skills or []
    missing_skills = record.missing_skills or []
    position_skills = set(position.skills or []) if position else set()
    extra_skills = [
        skill
        for skill in (resume.extracted_skills or [])
        if resume and skill not in position_skills
    ]
    final_score = round(float(record.final_score or 0), 2)
    return {
        "id": record.id,
        "resumeId": record.resume_id,
        "positionId": record.position_id,
        "resumeName": resume.file_name if resume else None,
        "positionTitle": position.title if position else None,
        "finalScore": final_score,
        "ragScore": round(float(record.rag_score or 0), 2),
        "graphScore": round(float(record.graph_score or 0), 2),
        "llmScore": round(float(record.llm_score or 0), 2),
        "matchedSkills": matched_skills,
        "missingSkills": missing_skills,
        "extraSkills": extra_skills,
        "llmReport": record.llm_report or "",
        "matchGrade": _grade(final_score),
        "recommendLevel": _recommend_level(final_score),
        "scoreDetails": {
            "graphWeight": 0.5,
            "llmWeight": 0.5,
            "formula": "finalScore = graphScore * 0.5 + llmScore * 0.5",
            "matchedSkillCount": len(matched_skills),
            "missingSkillCount": len(missing_skills),
        },
        "createdAt": dt(record.created_at),
    }


def interview_dict(record: InterviewRecord, position: Position | None = None) -> dict[str, Any]:
    return {
        "id": record.id,
        "positionId": record.position_id,
        "positionTitle": position.title if position else None,
        "userId": record.user_id,
        "difficulty": record.difficulty,
        "questionType": record.question_type,
        "questions": record.questions or [],
        "createdAt": dt(record.created_at),
    }


def _grade(score: float) -> str:
    if score >= 85:
        return "A"
    if score >= 70:
        return "B"
    if score >= 55:
        return "C"
    return "D"


def _recommend_level(score: float) -> int:
    if score >= 90:
        return 5
    if score >= 75:
        return 4
    if score >= 60:
        return 3
    if score >= 45:
        return 2
    return 1
