"""Application configuration using Pydantic Settings."""

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # API Keys
    anthropic_api_key: str = ""

    # Model settings
    claude_model: str = "claude-sonnet-4-20250514"

    # Paths
    output_dir: Path = Path("./output")
    tesseract_path: Path | None = None

    # Recording
    video_fps: int = 30
    video_quality: Literal["low", "medium", "high"] = "high"

    # Logging
    log_level: str = "INFO"

    # UI Recognition
    screenshot_delay_ms: int = 100
    action_delay_ms: int = 200

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.output_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
