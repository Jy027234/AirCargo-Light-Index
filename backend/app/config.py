"""Application configuration via Pydantic Settings."""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Lightweight configuration — no auth, no complex infra."""

    # App
    debug: bool = False
    app_name: str = "AirCargo Light Index"
    app_version: str = "1.0.0"

    # Database
    database_url: str = "sqlite:///./data/aircargo.db"

    # LLM — OpenAI-compatible (works with OpenAI, Azure, local proxies)
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    llm_timeout: int = 180
    llm_max_retries: int = 2

    # Alibaba DashScope (Qwen) — 通义千问
    dashscope_api_key: str | None = None
    dashscope_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    dashscope_model: str = "qwen-max"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()
