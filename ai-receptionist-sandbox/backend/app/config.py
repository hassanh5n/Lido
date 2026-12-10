from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_api_key: str = ""
    llm_model: str = "openai/gpt-oss-20b"
    jina_api_key: str = ""
    redis_url: str = "memory://"
    n8n_webhook_url: str = "http://n8n:5678/webhook/demo-book"
    n8n_demo_secret: str = "dev-secret"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
