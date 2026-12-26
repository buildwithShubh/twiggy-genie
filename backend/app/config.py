"""Environment-driven settings. Secrets never live in code."""
from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]
DEV_SECRET = "dev-only-secret-change-me-before-deploying-0123456789"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    environment: str = "development"
    database_url: str = "postgresql+psycopg://twiggy:twiggy@localhost:5432/twiggy"
    jwt_secret: str = DEV_SECRET
    jwt_ttl_minutes: int = 60 * 24
    # First administrator, created at startup when both are set. Never logged, never in the repo.
    admin_email: str = ""
    admin_password: str = ""
    admin_session_minutes: int = 60 * 8
    rate_limit_admin_login_per_min: int = 5
    mcp_token_default_days: int = 30
    mcp_token_max_days: int = 365
    mcp_tokens_per_user: int = 10
    cors_origins: str = "http://localhost:5173"
    enable_eval_endpoint: bool = True

    delivery_fee: int = 0
    rider_speed_kmph: float = 25.0
    confirmation_ttl_seconds: int = 600
    high_value_threshold: int = 2000
    order_step_seconds: int = 30
    enforce_open_hours: bool = False
    # Per-client limits (requests per minute). In-memory: per server process.
    rate_limit_login_per_min: int = 10
    rate_limit_register_per_min: int = 20
    rate_limit_eval_token_per_min: int = 60
    trust_proxy_headers: bool = False  # true behind Render/Vercel/nginx so the real client IP is used
    timezone: str = "Asia/Kolkata"

    # Public URL of the MCP endpoint the agent connects to.
    public_base_url: str = ""  # e.g. https://api.example.com; shown to users as the MCP address
    mcp_url: str = "http://127.0.0.1:8000/mcp"
    mcp_allowed_hosts: str = ""  # comma separated; empty disables Host-header checking

    # Any OpenAI-compatible chat-completions provider. Empty key => rule-based planner.
    # OPENAI_* names are the primary ones; LLM_* still work for other OpenAI-compatible providers.
    llm_api_key: str = Field("", validation_alias=AliasChoices("OPENAI_API_KEY", "LLM_API_KEY"))
    llm_base_url: str = Field("https://api.openai.com/v1", validation_alias=AliasChoices("OPENAI_BASE_URL", "LLM_BASE_URL"))
    llm_model: str = Field("gpt-4o-mini", validation_alias=AliasChoices("OPENAI_MODEL", "LLM_MODEL"))
    llm_timeout_seconds: float = 45.0
    llm_max_retries: int = 2
    llm_input_cost_per_mtok: float = 0.0
    llm_output_cost_per_mtok: float = 0.0

    @property
    def sqlalchemy_url(self) -> str:
        url = self.database_url
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_api_key and self.llm_model)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.environment == "production" and (
        settings.jwt_secret == DEV_SECRET or len(settings.jwt_secret) < 32
    ):
        raise RuntimeError("Set a strong JWT_SECRET (32+ characters) in production.")
    return settings
