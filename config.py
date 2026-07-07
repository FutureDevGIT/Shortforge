from pydantic_settings import BaseSettings
from pathlib import Path

class Settings(BaseSettings):
    WORK_DIR: Path = Path("./workdir")
    OUTPUT_DIR: Path = Path("./output")
    LOG_LEVEL: str = "INFO"

    # AI/Model Settings
    WHISPER_MODEL: str = "base" # Options: tiny, base, small, medium, large

    # Video Settings
    TARGET_DURATION_MIN: int = 15
    TARGET_DURATION_MAX: int = 60
    ASPECT_RATIO: str = "9:16"

    class Config:
        env_file = ".env"

settings = Settings()