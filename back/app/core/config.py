from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "smart-recruit"
    db_host: str = "localhost"
    db_port: int = 15432
    db_name: str = "smarthr"
    db_user: str = "smarthr"
    db_password: str = "smarthr123"
    redis_host: str = "localhost"
    redis_port: int = 6379
    neo4j_host: str = "localhost"
    neo4j_port: int = 7687
    neo4j_user: str = "neo4j"
    neo4j_password: str = "neo4j123"
    milvus_host: str = "localhost"
    milvus_port: int = 19530
    milvus_collection_name: str = "smart_hr_resumes"
    milvus_question_collection_name: str = "smart_hr_questions"
    milvus_embedding_dimension: int = 1536
    storage_path: str = "./uploads"
    jwt_secret: str = (
        "c21hcnQtaHItand0LXNlY3JldC1rZXktZm9yLWRldmVsb3BtZW50LW9ubHkt"
        "cGxlYXNlLWNoYW5nZS1pbi1wcm9kdWN0aW9u"
    )
    jwt_expiration_ms: int = 86_400_000
    jwt_refresh_expiration_ms: int = 604_800_000
    default_model: str = "aliyun"
    dashscope_api_key: str = ""
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
