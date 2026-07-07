import subprocess
from shortforge.pipeline.base_stage import BaseStage
from shortforge.models import VideoJob
from shortforge.logger_config import logger
from shortforge.config import settings
import os

class AudioExtractStage(BaseStage):
    def execute(self, job: VideoJob) -> VideoJob:
        if not job.video_path:
            raise ValueError("No video path available.")
        
        # Check if audio already exists (from previous run)
        expected_audio = str(settings.WORK_DIR / job.id / "audio.wav")
        if os.path.exists(expected_audio):
            logger.info(f"Using existing audio: {expected_audio}")
            job.audio_path = expected_audio
            return job
        
        # Create work directory if needed
        job_work_dir = settings.WORK_DIR / job.id
        os.makedirs(job_work_dir, exist_ok=True)
        
        audio_output = str(job_work_dir / "audio.wav")
        logger.info(f"Extracting audio to: {audio_output}")
        
        # FFmpeg command to extract audio
        cmd = [
            'ffmpeg', '-i', job.video_path,
            '-vn', '-acodec', 'pcm_s16le',
            '-ar', '16000', '-ac', '1',
            '-y', audio_output
        ]
        
        try:
            subprocess.run(cmd, check=True, capture_output=True, text=True)
            job.audio_path = audio_output
            logger.info("Audio extraction completed.")
        except subprocess.CalledProcessError as e:
            logger.error(f"FFmpeg failed: {e.stderr}")
            raise
        
        return job