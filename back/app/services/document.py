import re
from pathlib import Path

from bs4 import BeautifulSoup
from fastapi import UploadFile
from pypdf import PdfReader


SKILL_KEYWORDS = [
    "Java",
    "Spring Boot",
    "Spring Cloud",
    "Python",
    "FastAPI",
    "Django",
    "React",
    "Vue",
    "TypeScript",
    "JavaScript",
    "PostgreSQL",
    "MySQL",
    "Redis",
    "Docker",
    "Kubernetes",
    "Milvus",
    "Neo4j",
    "RAG",
    "NLP",
    "LLM",
    "PyTorch",
    "TensorFlow",
    "Git",
    "Linux",
]


async def parse_upload(file: UploadFile, target_path: Path, max_bytes: int | None = None) -> str:
    content = await file.read()
    if max_bytes is not None and len(content) > max_bytes:
        from app.core.errors import BusinessError

        raise BusinessError("文件大小不能超过 10MB")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(content)

    suffix = target_path.suffix.lower()
    if suffix == ".pdf":
        try:
            reader = PdfReader(str(target_path))
            return _clean_text("\n".join(page.extract_text() or "" for page in reader.pages))
        except Exception:
            return _clean_text(_decode_bytes(content))
    if suffix in {".docx"}:
        try:
            from docx import Document

            document = Document(str(target_path))
            return _clean_text("\n".join(p.text for p in document.paragraphs))
        except Exception:
            return _clean_text(_decode_bytes(content))
    if suffix in {".html", ".htm"}:
        return _clean_text(BeautifulSoup(_decode_bytes(content), "html.parser").get_text("\n"))
    return _clean_text(_decode_bytes(content))


def extract_skills(text: str) -> list[str]:
    found: list[str] = []
    try:
        from app.services.graph import SkillGraphService

        found.extend(SkillGraphService().extract_skills(text))
    except Exception:
        pass

    lowered = text.lower()
    for skill in SKILL_KEYWORDS:
        if skill.lower() in lowered and skill not in found:
            found.append(skill)
    tokens = re.findall(r"\b[A-Za-z][A-Za-z0-9+#.-]{1,24}\b", text)
    for token in tokens:
        if token in SKILL_KEYWORDS and token not in found:
            found.append(token)
    return _unique(found)


async def extract_skills_with_ai(text: str, user=None) -> list[str]:
    found = extract_skills(text)
    if not text:
        return found

    try:
        from app.services.ai import chat

        prompt = f"""
请从下面的简历内容中提取技术技能和关键软技能。
只返回技能名称列表，用逗号分隔，不要解释。

简历内容：
{text[:2000]}

技能列表：
""".strip()
        response = await chat(prompt, user)
        found.extend(_parse_skill_list(response))
    except Exception:
        pass

    return _unique(found)


def _decode_bytes(content: bytes) -> str:
    for encoding in ("utf-8", "gb18030", "latin-1"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="ignore")


def _clean_text(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text.replace("\x00", "")).strip()


def _parse_skill_list(text: str) -> list[str]:
    values: list[str] = []
    for raw in re.split(r"[,，、;；\n]", text or ""):
        skill = raw.strip().strip("-*•0123456789. ")
        if skill and len(skill) <= 50:
            values.append(skill)
    return values


def _unique(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        normalized = str(value).strip()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        result.append(normalized)
    return result
