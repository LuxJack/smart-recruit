import re
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import BusinessError
from app.models import MatchRecord, Position, Resume, User
from app.services.ai import chat
from app.services.graph import SkillGraphService, SkillMatchResult


GRAPH_WEIGHT = 0.5
LLM_WEIGHT = 0.5


@dataclass
class LLMEvaluation:
    score: float
    report: str


async def create_match(
    db: AsyncSession,
    resume: Resume,
    position: Position,
    user: User,
    *,
    commit: bool = True,
) -> MatchRecord:
    position_content = _build_position_content(position)
    required_skills = position.skills or []

    graph_service = SkillGraphService()
    candidate_skills = resume.extracted_skills or graph_service.extract_skills(resume.content)
    skill_match = graph_service.calculate_skill_match(candidate_skills, required_skills)
    graph_score = _clamp_score(skill_match.score * 100)

    llm_evaluation = await _evaluate_with_llm(
        resume_content=resume.content or "",
        position_content=position_content,
        candidate_skills=candidate_skills,
        required_skills=required_skills,
        skill_match=skill_match,
        graph_score=graph_score,
        user=user,
    )
    llm_score = _clamp_score(llm_evaluation.score)
    final_score = round((graph_score * GRAPH_WEIGHT) + (llm_score * LLM_WEIGHT), 2)

    record = MatchRecord(
        resume_id=resume.id,
        position_id=position.id,
        final_score=final_score,
        rag_score=0.0,
        graph_score=round(graph_score, 2),
        llm_score=round(llm_score, 2),
        matched_skills=skill_match.matched_skills,
        missing_skills=skill_match.missing_skills,
        llm_report=llm_evaluation.report,
        matched_by=user.id,
    )
    db.add(record)
    await db.flush()
    await db.refresh(record)
    if commit:
        await db.commit()
    return record


def ensure_found(value, message: str):
    if value is None:
        raise BusinessError(message, code=404, status_code=404)
    return value


async def _evaluate_with_llm(
    resume_content: str,
    position_content: str,
    candidate_skills: list[str],
    required_skills: list[str],
    skill_match: SkillMatchResult,
    graph_score: float,
    user: User,
) -> LLMEvaluation:
    try:
        prompt = _build_llm_prompt(
            resume_content=resume_content,
            position_content=position_content,
            candidate_skills=candidate_skills,
            required_skills=required_skills,
            skill_match=skill_match,
            graph_score=graph_score,
        )
        response = await chat(prompt, user)
        return _parse_llm_response(response)
    except Exception as exc:
        return LLMEvaluation(
            70.0,
            f"LLM evaluation is unavailable, using fallback score. Reason: {exc}",
        )


def _build_llm_prompt(
    resume_content: str,
    position_content: str,
    candidate_skills: list[str],
    required_skills: list[str],
    skill_match: SkillMatchResult,
    graph_score: float,
) -> str:
    return f"""
You are a professional HR recruiting expert. Evaluate how well the candidate matches the job.

Job description:
{_truncate(position_content, 1500)}

Candidate resume:
{_truncate(resume_content, 2000)}

Knowledge-graph skill matching result:
- Skill matching score: {graph_score:.1f}/100
- Matched skills: {_join_or_none(skill_match.matched_skills)}
- Missing skills: {_join_or_none(skill_match.missing_skills)}
- Extra candidate skills: {_join_or_none(skill_match.extra_skills)}

Candidate skills:
{_join_or_none(candidate_skills)}

Required skills:
{_join_or_none(required_skills)}

Evaluate these dimensions:
1. Work experience fit.
2. Technical ability fit, considering the knowledge-graph skill analysis.
3. Growth potential and learning ability.
4. Overall job readiness.

Return strictly in this format:
Score: <number from 0 to 100>
Report: <concise assessment within 200 Chinese characters>
""".strip()


def _parse_llm_response(response: str) -> LLMEvaluation:
    score = 70.0
    report = response.strip()

    score_match = re.search(r"(?:Score|评分)\s*[:：]\s*([0-9]+(?:\.[0-9]+)?)", response, re.IGNORECASE)
    if score_match:
        score = _clamp_score(float(score_match.group(1)))

    report_match = re.search(r"(?:Report|评估报告|评价报告)\s*[:：]\s*(.+)", response, re.IGNORECASE | re.DOTALL)
    if report_match:
        report = report_match.group(1).strip()

    return LLMEvaluation(score, report)


def _build_position_content(position: Position) -> str:
    parts = [
        f"Position: {position.title}",
        f"Company: {position.company or ''}",
        f"Experience: {position.experience or ''}",
        f"Education: {position.education or ''}",
        f"Responsibilities: {position.responsibilities or ''}",
        f"Requirements: {position.requirements or ''}",
    ]
    if position.skills:
        parts.append(f"Required skills: {', '.join(position.skills)}")
    return "\n".join(parts)


def _truncate(content: str | None, max_length: int) -> str:
    value = content or ""
    if len(value) <= max_length:
        return value
    return value[:max_length] + "..."


def _join_or_none(values: list[str]) -> str:
    return ", ".join(values) if values else "None"


def _clamp_score(value: float) -> float:
    return max(0.0, min(100.0, value))
