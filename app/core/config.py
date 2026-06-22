from pydantic_settings import BaseSettings
from pydantic import ConfigDict


class Settings(BaseSettings):
    app_name: str
    app_env: str

    api_host: str
    api_port: int

    database_url: str

    openai_api_key: str
    gemini_api_key: str
    claude_api_key: str
    deepseek_api_key: str

    projects_dir: str = "./generated"
    redis_url: str = "redis://localhost:6379/0"
    github_token: str = ""
    github_username: str = ""
    api_key: str = ""  # if set, all /api/projects routes require X-API-Key header

    model_config = ConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )


settings = Settings()