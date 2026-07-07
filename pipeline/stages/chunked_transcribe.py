import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from shortforge.pipeline.base_stage import BaseStage
from shortforge.models import VideoJob, TranscriptSegment
from shortforge.logger_config import logger
from faster_whisper import WhisperModel

class ChunkedTranscribeStage(BaseStage):
    """Fast parallel transcription for long videos - no PyTorch."""
    
    CHUNK_DURATION = 300  # 5 minutes
    
    def _detect_gpu(self):
        """Detect GPU without PyTorch."""
        try:
            result = subprocess.run(['nvidia-smi'], capture_output=True, text=True)
            if result.returncode == 0:
                return "cuda", "float16"
        except FileNotFoundError:
            pass
        return "cpu", "int8"
    
    def _get_audio_duration(self, audio_path):
        """Get duration using ffprobe."""
        cmd = [
            'ffprobe', '-v', 'error',
            '-show_entries', 'format=duration',
            '-of', 'default=noprint_wrappers=1:nokey=1',
            audio_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        return float(result.stdout.strip())
    
    def _split_audio(self, audio_path, output_dir, chunk_duration):
        """Split audio into chunks using FFmpeg."""
        duration = self._get_audio_duration(audio_path)
        chunks = []
        
        for i, start in enumerate(range(0, int(duration), chunk_duration)):
            end = min(start + chunk_duration, duration)
            chunk_path = os.path.join(output_dir, f"chunk_{i:03d}.wav")
            
            cmd = [
                'ffmpeg', '-y', '-i', audio_path,
                '-ss', str(start), '-to', str(end),
                '-ar', '16000', '-ac', '1',
                '-c:a', 'pcm_s16le',
                chunk_path
            ]
            subprocess.run(cmd, capture_output=True, check=True)
            chunks.append((chunk_path, start))
            
        logger.info(f"Created {len(chunks)} chunks")
        return chunks
    
    def _transcribe_chunk(self, args):
        """Transcribe single chunk."""
        chunk_path, time_offset, device, compute_type = args
        
        # Use tiny model for speed in chunks
        model = WhisperModel("tiny", device=device, compute_type=compute_type)
        
        segments, _ = model.transcribe(
            chunk_path,
            beam_size=5,
            vad_filter=True
        )
        
        results = []
        for seg in segments:
            results.append({
                'start': seg.start + time_offset,
                'end': seg.end + time_offset,
                'text': seg.text.strip(),
                'confidence': float(getattr(seg, 'avg_logprob', 1.0) or 1.0)
            })
        
        os.remove(chunk_path)
        return results
    
    def execute(self, job: VideoJob) -> VideoJob:
        if not job.audio_path:
            raise ValueError("No audio path available.")
        
        device, compute_type = self._detect_gpu()
        
        # Check duration
        duration = self._get_audio_duration(job.audio_path)
        logger.info(f"Audio duration: {duration/60:.1f} minutes")
        
        # For short videos, use standard transcription
        if duration < 600:  # < 10 min
            logger.info("Using standard transcription (short video)")
            model = WhisperModel("base", device=device, compute_type=compute_type)
            segments, _ = model.transcribe(
                job.audio_path,
                beam_size=5,
                vad_filter=True
            )
            
            job.transcript = [
                TranscriptSegment(
                    start=seg.start,
                    end=seg.end,
                    text=seg.text.strip(),
                    confidence=float(getattr(seg, 'avg_logprob', 1.0) or 1.0)
                ) for seg in segments
            ]
            return job
        
        # For long videos, use parallel chunks
        logger.info("Using chunked parallel transcription (long video)")
        
        with tempfile.TemporaryDirectory() as tmpdir:
            chunks = self._split_audio(job.audio_path, tmpdir, self.CHUNK_DURATION)
            
            # Prepare args
            args_list = [(path, offset, device, compute_type) for path, offset in chunks]
            
            # Process in parallel (4 workers max)
            all_results = []
            workers = min(4, len(chunks))
            
            with ThreadPoolExecutor(max_workers=workers) as executor:
                for result in executor.map(self._transcribe_chunk, args_list):
                    all_results.extend(result)
            
            # Sort and create segments
            all_results.sort(key=lambda x: x['start'])
            job.transcript = [TranscriptSegment(**r) for r in all_results]
            
        logger.info(f"Chunked transcription complete: {len(job.transcript)} segments")
        return job