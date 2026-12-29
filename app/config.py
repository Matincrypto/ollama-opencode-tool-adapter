from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ollama_base_url: str = Field(
        default="http://127.0.0.1:11434",
        validation_alias="OLLAMA_BASE_URL",
    )
    default_model: str = Field(
        default="qwen2.5-coder:7b",
        validation_alias="DEFAULT_MODEL",
    )
    adapter_host: str = Field(default="127.0.0.1", validation_alias="ADAPTER_HOST")
    adapter_port: int = Field(default=11435, validation_alias="ADAPTER_PORT")
    debug: bool = Field(default=False, validation_alias="DEBUG")
    request_timeout: float = Field(default=600.0, validation_alias="REQUEST_TIMEOUT")
    ollama_keep_alive: str = Field(
        default="-1",
        validation_alias="OLLAMA_KEEP_ALIVE",
        description='Ollama model retention (e.g. -1, 30m, 24h). -1 keeps loaded while adapter is used.',
    )

    @property
    def ollama_v1_base(self) -> str:
        return self.ollama_base_url.rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()