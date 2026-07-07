from shortforge.pipeline.base_stage import BaseStage
from shortforge.models import VideoJob, TranscriptSegment
from shortforge.logger_config import logger
from faster_whisper import WhisperModel
from shortforge.config import settings

class TranscribeStage(BaseStage):
    def execute(self, job: VideoJob) -> VideoJob:
        if not job.audio_path:
            raise ValueError("No audio path available.")

        logger.info("Starting transcription with Faster-Whisper...")

        # Load model
        # Note: Using 'base' model. For better accuracy, consider 'small' or 'medium' if you have GPU.
        # compute_type="int8" is used for CPU compatibility.
        model = WhisperModel(settings.WHISPER_MODEL, device="cpu", compute_type="int8")

        segments, info = model.transcribe(job.audio_path, beam_size=5)

        transcript_data = []
        for segment in segments:
            # Segment objects from faster_whisper do not have confidence scores.
            # We set confidence to 1.0 as a placeholder, or 0.0 if you prefer to mark it as unknown.
            transcript_data.append(TranscriptSegment(
                start=segment.start,
                end=segment.end,
                text=segment.text,
                confidence=1.0  # Placeholder since confidence is not available
            ))

        if not transcript_data:
            logger.warning("No transcript segments generated. The audio might be silent or invalid.")
            return job

        job.transcript = transcript_data
        logger.info(f"Transcription completed. {len(transcript_data)} segments generated.")
        return job