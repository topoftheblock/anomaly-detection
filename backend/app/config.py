from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # "openai" or "anthropic". The same provider + model is used for the neural
    # agents *and* the LLM-only baseline in the benchmark, so the comparison
    # isolates the architecture.
    llm_provider: str = "openai"

    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-5-5"
    anthropic_effort: str = "medium"

    # Whether the Verifier Agent may drop findings it judges ungrounded. With the
    # deterministic grounding check in place, the benchmark showed a small
    # verifier (gpt-4o-mini) removing only genuine findings, so by default it
    # explains findings but does not filter them.
    verifier_filter: bool = False

    # Z3 budget per document.
    solver_timeout_ms: int = 10_000
    max_conflicts: int = 25

    database_url: str = "sqlite:///./data/consistency.db"

    @property
    def llm_model(self) -> str:
        return self.openai_model if self.llm_provider == "openai" else self.anthropic_model

    @property
    def llm_enabled(self) -> bool:
        key = self.openai_api_key if self.llm_provider == "openai" else self.anthropic_api_key
        return bool(key)


settings = Settings()
