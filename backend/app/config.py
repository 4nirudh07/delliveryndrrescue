from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # TMS Integration
    tms_base_url: str = "https://d2fx6o52qv8n2b.cloudfront.net"
    tms_api_key: str = ""
    tms_rate_limit_rpm: int = 30
    tms_timeout_seconds: float = 12.0
    tms_max_retries: int = 4

    # Database
    database_url: str = f"sqlite:///{(ROOT_DIR / 'dellivery_ndr.db').as_posix()}"

    # Evaluation API
    enable_eval_endpoints: bool = True

    # Optional LLM provider ("none" | "openai" | "gemini")
    llm_provider: str = "none"
    llm_api_key: str = ""
    llm_model: str = ""

    # Operational parameters
    reminder_delay_minutes: int = 30
    estimated_cost_per_msg_inr: float = 0.35
    estimated_llm_cost_per_turn_inr: float = 0.15
    enable_voice_fallback: bool = True
    voice_provider: str = "simulated"  # "simulated" | "twilio"
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    cors_origins: str = "http://localhost:5173,http://localhost:8000,http://127.0.0.1:5173,http://127.0.0.1:8000"
    log_level: str = "INFO"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
