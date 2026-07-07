from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum

class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class ClipScore(BaseModel):
    emotion: float = 0.0
    curiosity: float = 0.0
    energy: float = 0.0
    virality: float = 0.0
    final_score: float = 0.0

class SelectedClip(BaseModel):
    start_time: float
    end_time: float
    text: str
    score: ClipScore
    reason: str

class TranscriptSegment(BaseModel):
    start: float
    end: float
    text: str
    confidence: float

class VideoJob(BaseModel):
    id: str
    url: str
    status: JobStatus = JobStatus.PENDING
    error_message: Optional[str] = None

    # Paths
    video_path: Optional[str] = None
    audio_path: Optional[str] = None
    transcript_path: Optional[str] = None

    # Data
    metadata: Optional[Dict[str, Any]] = None
    transcript: List[TranscriptSegment] = []
    selected_clips: List[SelectedClip] = []
    exported_files: List[str] = []

    # Stats
    created_at: datetime = Field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None

class PipelineResult(BaseModel):
    success: bool
    job_id: str
    message: str
    output_files: List[str] = []