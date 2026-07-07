from shortforge.pipeline.base_stage import BaseStage
from shortforge.models import VideoJob, TranscriptSegment
from shortforge.logger_config import logger
from faster_whisper import WhisperModel
import subprocess
import os

class TranscribeStage(BaseStage):
    def _detect_gpu(self):
        """Detect GPU without PyTorch."""
        # Check for NVIDIA GPU
        try:
            result = subprocess.run(
                ['nvidia-smi'], 
                capture_output=True, 
                text=True
            )
            if result.returncode == 0:
                logger.info("NVIDIA GPU detected")
                return "cuda", "float16"
        except FileNotFoundError:
            pass
        
        # Check for AMD GPU (ROCm)
        try:
            result = subprocess.run(
                ['rocminfo'], 
                capture_output=True, 
                text=True
            )
            if result.returncode == 0:
                logger.info("AMD GPU detected")
                return "cuda", "float16"  # ROCm uses CUDA API
        except FileNotFoundError:
            pass
        
        logger.info("No GPU detected, using CPU")
        return "cpu", "int8"
    
    def execute(self, job: VideoJob) -> VideoJob:
        if not job.audio_path:
            raise ValueError("No audio path available.")
            
        logger.info("Starting transcription...")
        
        device, compute_type = self._detect_gpu()
        logger.info(f"Using device: {device}, compute_type: {compute_type}")
        
        # Use smaller model for faster processing
        model_name = "tiny" if device == "cpu" else "base"
        
        model = WhisperModel(model_name, device=device, compute_type=compute_type)
        
        # VAD filter skips silent parts (major speedup for long videos)
        segments, info = model.transcribe(
            job.audio_path,
            beam_size=5,
            best_of=5,
            temperature=0.0,
            condition_on_previous_text=True,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500)
        )
        
        transcript_data = []
        for seg in segments:
            confidence_val = getattr(seg, 'avg_logprob', None) or 1.0
            
            transcript_data.append(TranscriptSegment(
                start=seg.start,
                end=seg.end,
                text=seg.text.strip(),
                confidence=float(confidence_val)
            ))
            
        if not transcript_data:
            logger.warning("No transcript segments generated.")
            return job
            
        job.transcript = transcript_data
        logger.info(f"Transcription complete: {len(transcript_data)} segments")
        
        return job