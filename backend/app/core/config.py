"""Application configuration — all values read from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Application
    app_name: str = "Freight Invoice Auditor"
    app_env: str = Field("development", alias="APP_ENV")
    debug: bool = Field(True, alias="DEBUG")
    secret_key: str = Field(..., alias="SECRET_KEY")
    access_token_expire_minutes: int = Field(30, alias="ACCESS_TOKEN_EXPIRE_MINUTES")

    # Database
    postgres_server: str = Field("db", alias="POSTGRES_SERVER")
    postgres_user: str = Field("freight", alias="POSTGRES_USER")
    postgres_password: str = Field(..., alias="POSTGRES_PASSWORD")
    postgres_db: str = Field("freight_auditor", alias="POSTGRES_DB")
    database_url: str = Field(..., alias="DATABASE_URL")
    test_database_url: str = Field(..., alias="TEST_DATABASE_URL")

    # LLM
    llm_provider: str = Field("fake", alias="LLM_PROVIDER")
    openai_api_key: str | None = Field(None, alias="OPENAI_API_KEY")
    anthropic_api_key: str | None = Field(None, alias="ANTHROPIC_API_KEY")
    llm_model: str = Field("gpt-4o-mini", alias="LLM_MODEL")
    llm_temperature: float = Field(0.0, alias="LLM_TEMPERATURE")
    llm_max_retries: int = Field(2, alias="LLM_MAX_RETRIES")
    llm_timeout_seconds: float = Field(60.0, alias="LLM_TIMEOUT_SECONDS")
    llm_cost_limit_usd: float = Field(1.0, alias="LLM_COST_LIMIT_USD")

    # File storage
    upload_dir: str = Field("/app/uploads", alias="UPLOAD_DIR")
    max_upload_size_mb: int = Field(25, alias="MAX_UPLOAD_SIZE_MB")
    allowed_extensions: str = Field(".pdf,.png,.jpg,.jpeg,.csv", alias="ALLOWED_EXTENSIONS")

    # Security
    bcrypt_rounds: int = Field(12, alias="BCRYPT_ROUNDS")
    algorithm: str = Field("HS256", alias="ALGORITHM")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "case_sensitive": False, "extra": "ignore"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()


def get_database_url(is_test: bool = False) -> str:
    return settings.test_database_url if is_test else settings.database_url
