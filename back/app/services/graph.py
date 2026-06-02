from app.core.config import get_settings


class SkillMatchResult:
    def __init__(
        self,
        score: float,
        matched_skills: list[str] | None = None,
        missing_skills: list[str] | None = None,
        extra_skills: list[str] | None = None,
    ):
        self.score = score
        self.matched_skills = matched_skills or []
        self.missing_skills = missing_skills or []
        self.extra_skills = extra_skills or []


class SkillGraphService:
    def __init__(self):
        self.settings = get_settings()
        self._driver = None
        self._all_skills_cache: list[dict] | None = None

    def available(self) -> bool:
        try:
            self._get_driver()
            return True
        except Exception:
            return False

    def related_skills(self, skills: list[str]) -> set[str]:
        if not skills:
            return set()
        try:
            driver = self._get_driver()
            with driver.session() as session:
                result = session.run(
                    """
                    MATCH (s)
                    WHERE s.name IN $skills
                    OPTIONAL MATCH (s)-[*1..2]-(r)
                    RETURN DISTINCT coalesce(r.name, s.name) AS name
                    """,
                    skills=skills,
                )
                return {record["name"] for record in result if record["name"]}
        except Exception:
            return set(skills)

    def extract_skills(self, text: str | None) -> list[str]:
        if not text:
            return []
        lower_text = text.lower()
        extracted: list[str] = []
        for skill in self._all_skills():
            name = skill.get("name")
            if not name:
                continue
            if name.lower() in lower_text:
                extracted.append(name)
                continue
            for keyword in skill.get("keywords") or []:
                if keyword and str(keyword).lower() in lower_text:
                    extracted.append(name)
                    break
        return _unique(extracted)

    def calculate_skill_match(
        self,
        candidate_skills: list[str] | None,
        required_skills: list[str] | None,
    ) -> SkillMatchResult:
        required = _unique(required_skills or [])
        candidates = _unique(candidate_skills or [])
        if not required:
            return SkillMatchResult(1.0, [], [], [])
        if not candidates:
            return SkillMatchResult(0.0, [], required, [])

        candidate_set = set(candidates)
        required_set = set(required)
        matched: list[str] = []
        missing: list[str] = []
        total_score = 0.0

        for skill in required:
            if skill in candidate_set:
                matched.append(skill)
                total_score += 1.0
                continue
            partial = self._partial_match(skill, candidate_set)
            if partial > 0:
                matched.append(f"{skill} (partial match)")
                total_score += partial
            else:
                missing.append(skill)

        extra = [skill for skill in candidates if skill not in required_set]
        return SkillMatchResult(total_score / len(required), matched, missing, extra)

    def _partial_match(self, required_skill: str, candidate_set: set[str]) -> float:
        try:
            if candidate_set & set(self._skill_names(self._query_skills(
                "MATCH (s:Skill {name: $skill})-[:REQUIRES]->(n:Skill) RETURN n",
                required_skill,
            ))):
                return 0.3
            if candidate_set & set(self._skill_names(self._query_skills(
                "MATCH (s:Skill {name: $skill})-[:RELATED_TO]-(n:Skill) RETURN n",
                required_skill,
            ))):
                return 0.5
            if candidate_set & set(self._skill_names(self._query_skills(
                "MATCH (s:Skill {name: $skill})<-[:REQUIRES]-(n:Skill) RETURN n",
                required_skill,
            ))):
                return 0.8
        except Exception:
            return 0.0
        return 0.0

    def _all_skills(self) -> list[dict]:
        if self._all_skills_cache is not None:
            return self._all_skills_cache
        try:
            driver = self._get_driver()
            with driver.session() as session:
                result = session.run("MATCH (s:Skill) RETURN s")
                self._all_skills_cache = [_node_to_dict(record["s"]) for record in result]
        except Exception:
            self._all_skills_cache = []
        return self._all_skills_cache

    def _query_skills(self, query: str, skill: str) -> list[dict]:
        driver = self._get_driver()
        with driver.session() as session:
            result = session.run(query, skill=skill)
            return [_node_to_dict(record["n"]) for record in result if record.get("n")]

    def _skill_names(self, skills: list[dict]) -> list[str]:
        return [skill["name"] for skill in skills if skill.get("name")]

    def _get_driver(self):
        if self._driver is None:
            from neo4j import GraphDatabase

            self._driver = GraphDatabase.driver(
                f"bolt://{self.settings.neo4j_host}:{self.settings.neo4j_port}",
                auth=(self.settings.neo4j_user, self.settings.neo4j_password),
            )
        return self._driver


def _node_to_dict(node) -> dict:
    return dict(node.items()) if hasattr(node, "items") else dict(node)


def _unique(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        if not value or value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result
