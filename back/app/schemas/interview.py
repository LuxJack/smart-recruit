from app.schemas.common import CamelModel


class GenerateQuestionsRequest(CamelModel):
    position_id: int | None = None
    skills: list[str] | None = None
    difficulty: str | None = "MIDDLE"
    count: int | None = 5
    question_type: str | None = "TECHNICAL"
    include_answers: bool | None = True
    business_domain: str | None = None
