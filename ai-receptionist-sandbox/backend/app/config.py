from urllib.parse import urlparse

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from urllib.parse import urlparse


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_api_key: str = ""
    llm_model: str = "openai/gpt-oss-20b"
    jina_api_key: str = ""
    redis_url: str = "memory://"
    n8n_webhook_url: str = "http://n8n:5678/webhook/demo-book"
    n8n_demo_secret: str = "dev-secret"

    # Comma-separated list, e.g. "https://lido-ai.vercel.app,http://localhost:5173"
    cors_origins: str = "https://lido-ai.vercel.app"
    app_env: str = "development"

    @property
    def allowed_origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]

    @model_validator(mode="after")
    def require_shared_production_secrets(self):
        if self.app_env.lower() == "production":
            if self.redis_url.startswith("memory://"):
                raise ValueError("Production requires shared Redis storage")
            if len(self.n8n_demo_secret) < 32 or self.n8n_demo_secret == "dev-secret":
                raise ValueError("Production requires an N8N_DEMO_SECRET of at least 32 characters")
            llm_url = urlparse(self.llm_base_url)
            webhook_url = urlparse(self.n8n_webhook_url)
            if llm_url.scheme != "https":
                raise ValueError("Production requires HTTPS for the LLM provider")
            if webhook_url.username or webhook_url.password or not webhook_url.hostname:
                raise ValueError("Production requires a valid N8N_WEBHOOK_URL without embedded credentials")
            if webhook_url.scheme != "https" and not (
                webhook_url.scheme == "http" and webhook_url.hostname in {"n8n", "localhost"}
            ):
                raise ValueError("Production requires HTTPS for external booking webhooks")
        return self

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
