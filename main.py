import uuid
import sys
import os
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shortforge.models import VideoJob
from shortforge.pipeline.pipeline import Pipeline
from shortforge.pipeline.stages.download import DownloadStage
from shortforge.pipeline.stages.audio_extract import AudioExtractStage
from shortforge.pipeline.stages.transcribe import TranscribeStage
from shortforge.pipeline.stages.chunked_transcribe import ChunkedTranscribeStage
from shortforge.pipeline.stages.clip_selector import ClipSelectorStage
from shortforge.pipeline.stages.editor import EditorStage
from shortforge.pipeline.stages.subtitle_burner import SubtitleBurnerStage
from shortforge.config import settings
from shortforge.logger_config import setup_logger

def main():
    logger = setup_logger(settings.LOG_LEVEL)
    
    print("\n" + "="*50)
    print("ShortForge - AI Video Clip Generator")
    print("="*50)
    
    # Choose input type
    print("\nInput source:")
    print("  1. YouTube URL")
    print("  2. Local video file")
    
    choice = input("Select (1/2, default: 1): ").strip()
    use_local = choice == "2"
    
    if use_local:
        # Local file path
        video_path = input("Enter video file path: ").strip()
        video_path = video_path.strip('"')  # Remove quotes if present
        
        if not os.path.exists(video_path):
            print(f"❌ File not found: {video_path}")
            return
        
        url = None  # No URL for local file
        print(f"✓ Using local file: {video_path}")
        
    else:
        # YouTube URL
        url = input("\nEnter YouTube URL: ").strip()
        if not url:
            logger.error("No URL provided.")
            return
        video_path = None
    
    # Processing options
    print("\nOptions:")
    print("  1. Standard (any length)")
    print("  2. Fast mode (parallel chunks, recommended for >10 min)")
    
    fast_mode = input("Select (1/2, default: 1): ").strip() == "2"
    
    sub_choice = input("\nAdd subtitles? (y/n, default: y): ").strip().lower()
    add_subtitles = sub_choice != 'n'
    
    print(f"\nSettings:")
    print(f"  Source: {'Local file' if use_local else 'YouTube'}")
    print(f"  Mode: {'Fast/Parallel' if fast_mode else 'Standard'}")
    print(f"  Subtitles: {'Yes' if add_subtitles else 'No'}")
    
    job_id = str(uuid.uuid4())
    job = VideoJob(id=job_id, url=url if url else "local_file")
    
    # For local files, set video path directly and skip download
    if use_local:
        job.video_path = video_path
        # Get file metadata
        file_size = os.path.getsize(video_path) / (1024*1024)
        job.metadata = {
            "title": Path(video_path).stem,
            "source": "local_file",
            "file_size_mb": f"{file_size:.1f}"
        }
        print(f"✓ File loaded: {file_size:.1f} MB")
    
    # Build pipeline stages
    stages = []
    
    # Only add download stage for YouTube URLs
    if not use_local:
        stages.append(DownloadStage())
    
    stages.extend([
        AudioExtractStage(),
        ChunkedTranscribeStage() if fast_mode else TranscribeStage(),
        ClipSelectorStage(),
        EditorStage(),
    ])
    
    if add_subtitles:
        stages.append(SubtitleBurnerStage())
    
    pipeline = Pipeline(stages)
    result = pipeline.run(job)
    
    if result.status == "completed":
        print(f"\n{'='*50}")
        print(f"✅ SUCCESS! {len(result.exported_files)} clips generated")
        print(f"{'='*50}")
        print(f"Base location: {settings.OUTPUT_DIR.absolute()}")
        print(f"\nGenerated clips:")
        for i, clip_dir in enumerate(result.exported_files, 1):
            print(f"\n  📁 Clip {i}: {clip_dir}")
            print(f"     └─ video.mp4")
        print(f"\n{'='*50}")
    else:
        print(f"\n❌ Failed: {result.error_message}")

if __name__ == "__main__":
    main()