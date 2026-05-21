from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = ""
    SECRET_KEY: str = "change-me-in-production"

    AZURE_CLIENT_ID: str = ""
    AZURE_CLIENT_SECRET: str = ""
    AZURE_TENANT_ID: str = ""
    AZURE_REDIRECT_URI: str = ""
    AUTH_MODE: str = "azure"

    TEAMS_WEBHOOK_URL: str = ""
    GRAPH_MAIL_SENDER: str = ""
    GRAPH_DEFAULT_RECIPIENTS: str = ""

    SESSION_MAX_AGE: int = 28800  # 8 hours
    DEBUG: bool = False
    AUTO_MIGRATE_ON_STARTUP: bool = False

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}

    @field_validator("DEBUG", mode="before")
    @classmethod
    def normalize_debug(cls, value):
        if isinstance(value, bool):
            return value
        if value is None:
            return False
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"1", "true", "yes", "on", "debug", "dev", "development"}:
                return True
            if normalized in {"0", "false", "no", "off", "release", "prod", "production"}:
                return False
        return value

    @field_validator("AUTH_MODE", mode="before")
    @classmethod
    def normalize_auth_mode(cls, value):
        normalized = (value or "azure").strip().lower()
        if normalized not in {"azure", "local", "hybrid"}:
            return "azure"
        return normalized


settings = Settings()
