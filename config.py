from pydantic_settings import BaseSettings
from pathlib import Path

class Settings(BaseSettings):
    WORK_DIR: Path = Path("./workdir")
    OUTPUT_DIR: Path = Path("./output")
    LOG_LEVEL: str = "INFO"
    
    # AI/Model Settings
    WHISPER_MODEL: str = "base"  # tiny, base, small, medium, large
    
    # Performance Settings
    USE_CHUNKED_TRANSCRIPTION: bool = True  # Enable for videos > 10 min
    CHUNK_DURATION_SECONDS: int = 300      # 5 min chunks
    MAX_PARALLEL_CHUNKS: int = 4
    
    # Video Settings
    TARGET_DURATION_MIN: int = 15
    TARGET_DURATION_MAX: int = 60
    ASPECT_RATIO: str = "9:16"
    
    # Subtitle Settings
    ADD_SUBTITLES: bool = True
    
    class Config:
        env_file = ".env"

settings = Settings()