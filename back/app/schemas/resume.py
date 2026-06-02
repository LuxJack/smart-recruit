from app.schemas.common import CamelModel


class ResumeUploadResponse(CamelModel):
    resume_id: int
    file_name: str
    parsed_content: str
    extracted_skills: list[str]
    message: str
