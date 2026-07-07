from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-4-5"

    sla_hours: int = 48
    variance_threshold: float = 0.20
    auto_resolve_confidence: float = 0.90

    database_url: str = "sqlite:///./data/anomaly_detection.db"

    @property
    def llm_enabled(self) -> bool:
        return bool(self.anthropic_api_key)


settings = Settings()
