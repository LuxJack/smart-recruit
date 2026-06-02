from app.schemas.common import CamelModel


class MatchRequest(CamelModel):
    resume_id: int
    position_id: int
