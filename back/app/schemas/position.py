from app.schemas.common import CamelModel


class PositionBase(CamelModel):
    title: str
    company: str | None = None
    salary_range: str | None = None
    experience: str | None = None
    education: str | None = None
    location: str | None = None
    responsibilities: str | None = None
    requirements: str | None = None
    skills: list[str] | None = None


class PositionCreateRequest(PositionBase):
    pass


class PositionUpdateRequest(CamelModel):
    title: str | None = None
    company: str | None = None
    salary_range: str | None = None
    experience: str | None = None
    education: str | None = None
    location: str | None = None
    responsibilities: str | None = None
    requirements: str | None = None
    skills: list[str] | None = None
