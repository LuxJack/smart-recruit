import json
from typing import Any

from app.core.config import get_settings
from app.models import Position, User
from app.services.ai import chat_messages, embed
from app.services.vector import MilvusVectorStore, VectorDocument


DEFAULT_DIFFICULTY = "MIDDLE"
DEFAULT_COUNT = 5
DEFAULT_QUESTION_TYPE = "MIXED"
DEFAULT_BUSINESS_DOMAIN = "企业金融/支付"


async def generate_questions(
    skills: list[str] | None,
    difficulty: str | None = DEFAULT_DIFFICULTY,
    count: int | None = DEFAULT_COUNT,
    question_type: str | None = DEFAULT_QUESTION_TYPE,
    include_answers: bool = True,
    position: Position | None = None,
    business_domain: str | None = None,
    user: User | None = None,
) -> list[dict]:
    normalized_difficulty = (difficulty or DEFAULT_DIFFICULTY).upper()
    normalized_type = (question_type or DEFAULT_QUESTION_TYPE).upper()
    normalized_count = max(1, min(int(count or DEFAULT_COUNT), 20))
    domain = business_domain or DEFAULT_BUSINESS_DOMAIN

    generation_skills = _skills_for_generation(position, skills)
    if not generation_skills:
        generation_skills = ["沟通能力", "问题分析", "项目经验"]

    question_bank = QuestionBankService()
    context_entries = await question_bank.search_similar_questions(
        skills=generation_skills,
        difficulty=normalized_difficulty,
        question_type=normalized_type,
        business_domain=domain,
        top_k=8,
    )
    prompt = _build_prompt(
        skills=generation_skills,
        difficulty=normalized_difficulty,
        count=normalized_count,
        question_type=normalized_type,
        include_answers=include_answers,
        business_domain=domain,
        kb_context=question_bank.format_context(context_entries),
    )

    messages = [
        {
            "role": "system",
            "content": (
                "你是 Smart-Recruit 科技的中文面试官助手，服务于企业金融/支付业务招聘。"
                "请优先复用或改写内部题库，所有输出必须使用简体中文。"
                "只返回 JSON 数组，不要输出解释、Markdown 或代码块。"
            ),
        },
        {"role": "user", "content": prompt},
    ]

    try:
        response = await chat_messages(messages, user)
        questions = _parse_questions(response, include_answers)
        if questions:
            return _limit_questions(questions, normalized_count)
    except Exception:
        pass

    return _default_questions(generation_skills, normalized_count, normalized_difficulty, normalized_type, include_answers)


class QuestionBankService:
    def __init__(self):
        self.store = MilvusVectorStore(get_settings().milvus_question_collection_name)

    async def search_similar_questions(
        self,
        skills: list[str],
        difficulty: str,
        question_type: str,
        business_domain: str,
        top_k: int = 8,
    ) -> list[dict[str, Any]]:
        try:
            query = self._build_query(skills, difficulty, question_type, business_domain)
            query_embedding = await embed(query)
            docs = self.store.similarity_search(query_embedding, top_k)
            return [self._entry_from_doc(doc) for doc in docs]
        except Exception:
            return []

    def format_context(self, entries: list[dict[str, Any]]) -> str:
        if not entries:
            return "【未命中内部题库，请围绕 Smart-Recruit 科技的企业金融/支付业务生成新题。】"
        lines: list[str] = []
        for entry in entries:
            lines.append(f"- 题目：{entry.get('question') or entry.get('content') or ''}")
            if entry.get("answer"):
                lines.append(f"  答案要点：{entry['answer']}")
            tags = [
                f"domain={entry.get('domain') or DEFAULT_BUSINESS_DOMAIN}",
                f"difficulty={entry.get('difficulty') or ''}",
                f"type={entry.get('type') or ''}",
            ]
            lines.append(f"  标签：{', '.join(tag for tag in tags if not tag.endswith('='))}")
        return "\n".join(lines)

    def _build_query(self, skills: list[str], difficulty: str, question_type: str, business_domain: str) -> str:
        return (
            f"Smart-Recruit 科技 面试题 技能={', '.join(skills)} "
            f"难度={difficulty} 题型={question_type} 业务={business_domain}"
        )

    def _entry_from_doc(self, doc: VectorDocument) -> dict[str, Any]:
        metadata = doc.metadata or {}
        return {
            "id": doc.id,
            "content": doc.content,
            "question": metadata.get("question") or doc.content,
            "answer": metadata.get("answer") or "",
            "difficulty": metadata.get("difficulty"),
            "type": metadata.get("type"),
            "domain": metadata.get("domain"),
            "tags": metadata.get("tags") or [],
            "score": doc.score,
        }


def _skills_for_generation(position: Position | None, request_skills: list[str] | None) -> list[str]:
    skills: list[str] = []
    if position and position.skills:
        skills.extend(position.skills)
    if request_skills:
        skills.extend(request_skills)
    return _unique(skills)


def _build_prompt(
    skills: list[str],
    difficulty: str,
    count: int,
    question_type: str,
    include_answers: bool,
    business_domain: str,
    kb_context: str,
) -> str:
    difficulty_desc = {
        "JUNIOR": "初级，1-3 年经验，考察基础概念和简单实践",
        "SENIOR": "高级，5 年以上经验，考察架构设计、稳定性、复杂场景取舍和线上治理",
    }.get(difficulty, "中级，3-5 年经验，考察原理理解、工程实践和问题拆解")
    type_desc = {
        "TECHNICAL": "技术题，围绕代码、架构、原理、排障或性能优化",
        "BEHAVIORAL": "行为题，围绕过往经历、协作、推进和复盘",
        "SCENARIO": "情景题，围绕真实业务场景的问题解决",
    }.get(question_type, "混合题型，技术题、行为题、情景题均衡分布")

    answer_rule = (
        "- 每道题必须包含 answerPoints，answerPoints 必须是中文字符串，不要返回数组。\n"
        if include_answers
        else "- 不要包含 answerPoints 字段。\n"
    )
    return f"""
请为 Smart-Recruit 科技生成中文面试题。

技能要求：
{', '.join(skills)}

公司与业务背景：
- 公司：Smart-Recruit 科技。
- 业务域：{business_domain}。
- 典型场景包括企业账户、付款/收款、对账、清结算、额度、风控、幂等、重试、通道路由、灰度发布和线上故障治理。

内部题库上下文：
{kb_context}

生成要求：
- 难度：{difficulty_desc}。
- 题目数量：{count}。
- 题目类型：{type_desc}。
- 题干必须是简体中文，并出现“Smart-Recruit 科技”或“我们公司”。
- 题目必须贴合候选人技能和企业金融/支付业务，不要写成英文，不要生成泛泛的八股题。
- 优先复用或改写内部题库；题库不相关时，再生成新的业务化题目。
- skill 字段必须是一个中文或技术名字符串，例如 "FastAPI" 或 "Redis"，不要返回数组。
- evaluationDimension 必须是中文字符串。
{answer_rule}

只返回 JSON 数组，每个元素必须包含：
- question
- type: TECHNICAL、BEHAVIORAL 或 SCENARIO
- difficulty: JUNIOR、MIDDLE 或 SENIOR
- skill
- evaluationDimension
- answerPoints（当要求包含答案时）
""".strip()


def _parse_questions(response: str, include_answers: bool) -> list[dict]:
    try:
        parsed = json.loads(_extract_json_array(response))
    except Exception:
        return []
    if not isinstance(parsed, list):
        return []

    questions: list[dict] = []
    for item in parsed:
        if not isinstance(item, dict) or not item.get("question"):
            continue
        question = {
            "question": _field_to_text(item.get("question")),
            "type": str(item.get("type") or "TECHNICAL").upper(),
            "difficulty": str(item.get("difficulty") or DEFAULT_DIFFICULTY).upper(),
            "skill": _field_to_text(item.get("skill")),
            "evaluationDimension": _field_to_text(item.get("evaluationDimension") or "技术深度、业务理解、方案取舍和生产实践"),
        }
        if include_answers:
            question["answerPoints"] = _field_to_text(item.get("answerPoints") or "")
        questions.append(question)
    return questions


def _extract_json_array(response: str) -> str:
    start = response.find("[")
    end = response.rfind("]")
    if start >= 0 and end > start:
        return response[start : end + 1]
    return response


def _default_questions(
    skills: list[str],
    count: int,
    difficulty: str,
    question_type: str,
    include_answers: bool,
) -> list[dict]:
    templates = [
        "在 Smart-Recruit 科技的企业支付系统中，如果要用 {skill} 支撑高并发请求下的幂等与重试，你会如何设计请求标识、状态流转和异常补偿？",
        "我们公司的清结算批处理需要用到 {skill}。如果批处理中途失败，如何拆分事务、记录进度并保证可重入恢复？",
        "在企业账户的额度与风控场景中，如何结合 {skill} 设计单笔限额、日累计限额和实时拦截能力？",
        "Smart-Recruit 科技做支付通道路由灰度时，如何利用 {skill} 实现动态权重、失败降级、回滚和可观测性？",
        "请结合一次企业支付或对账场景的线上故障，说明你会如何用 {skill} 定位问题、止血、修复并复盘。",
    ]
    normalized_type = "TECHNICAL" if question_type == "MIXED" else question_type
    result: list[dict] = []
    for index in range(count):
        skill = skills[index % len(skills)]
        question = {
            "question": templates[index % len(templates)].format(skill=skill),
            "type": normalized_type,
            "difficulty": difficulty,
            "skill": skill,
            "evaluationDimension": "技术深度、业务理解、方案取舍、稳定性意识和生产实践经验",
        }
        if include_answers:
            question["answerPoints"] = (
                "重点关注是否能讲清架构边界、数据一致性保障、幂等设计、失败处理、监控告警、灰度回滚以及业务风险控制。"
            )
        result.append(question)
    return result


def _limit_questions(questions: list[dict], count: int) -> list[dict]:
    return questions[:count]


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


def _field_to_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "、".join(_field_to_text(item) for item in value if _field_to_text(item))
    if isinstance(value, dict):
        return "；".join(f"{key}: {_field_to_text(val)}" for key, val in value.items())
    return str(value).strip()
