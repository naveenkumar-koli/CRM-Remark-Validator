import sys
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def get_app_dir() -> Path:
    """Returns the base directory of the application:
    - If running as a frozen PyInstaller EXE, the folder containing the .exe.
    - If running from source, the project root directory.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=str(get_app_dir() / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "CRM Remark Quality Validator"
    app_version: str = "1.0.0"
    environment: str = "production"
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = 8027
    log_level: str = "INFO"
    log_remark_text: bool = False

    model_id: str = "MoritzLaurer/deberta-v3-xsmall-zeroshot-v1.1-all-33"
    model_path: Path = Path("models/deberta-v3-xsmall-zeroshot-v1.1-all-33")
    model_auto_download: bool = False
    model_device: str = "cpu"
    model_max_length: int = 256
    model_cpu_threads: int = 0

    # Sentence-Transformer semantic scorer (primary classifier)
    semantic_model_id: str = "sentence-transformers/all-MiniLM-L6-v2"
    semantic_model_path: Path = Path("models/all-MiniLM-L6-v2")

    # Local GGUF LLM for suggestions (llama-cpp-python, fully offline)
    local_llm_enabled: bool = True
    local_llm_path: Path = Path("../Qwen/Qwen3.5-9B-UD-Q4_K_XL.gguf")
    local_llm_threads: int = 4

    enable_gpt_suggestions: bool = True
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o"
    openai_timeout_seconds: float = 20.0
    openai_max_retries: int = 2

    max_remark_chars: int = 2000
    cors_origins: str = "http://127.0.0.1:8027,http://localhost:8027,http://127.0.0.1:8000,http://localhost:8000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
