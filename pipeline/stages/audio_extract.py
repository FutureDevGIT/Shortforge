import subprocess
from shortforge.pipeline.base_stage import BaseStage
from shortforge.models import VideoJob
from shortforge.logger_config import logger
from shortforge.config import settings

class AudioExtractStage(BaseStage):
    def execute(self, job: VideoJob) -> VideoJob:
        if not job.video_path:
            raise ValueError("No video path available. Download stage failed.")
            
        audio_output = str(settings.WORK_DIR / f"{job.id}/audio.wav")
        logger.info(f"Extracting audio to: {audio_output}")
        
        # FFmpeg command to extract audio, convert to mono 16kHz WAV
        cmd = [
            'ffmpeg', '-i', job.video_path,
            '-vn', '-acodec', 'pcm_s16le',
            '-ar', '16000', '-ac', '1',
            '-y', audio_output
        ]
        
        subprocess.run(cmd, check=True, capture_output=True)
        job.audio_path = audio_output
        logger.info("Audio extraction completed.")
        return job