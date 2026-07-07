import uuid
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shortforge.models import VideoJob
from shortforge.pipeline.pipeline import Pipeline
from shortforge.pipeline.stages.download import DownloadStage
from shortforge.pipeline.stages.audio_extract import AudioExtractStage
from shortforge.pipeline.stages.transcribe import TranscribeStage
from shortforge.pipeline.stages.clip_selector import ClipSelectorStage
from shortforge.pipeline.stages.editor import EditorStage
from shortforge.pipeline.stages.subtitle_burner import SubtitleBurnerStage
from shortforge.config import settings
from shortforge.logger_config import setup_logger

def main():
    logger = setup_logger(settings.LOG_LEVEL)
    
    url = input("Enter YouTube URL: ")
    if not url:
        logger.error("No URL provided.")
        return

    job_id = str(uuid.uuid4())
    job = VideoJob(id=job_id, url=url)
    
    stages = [
        DownloadStage(),
        AudioExtractStage(),
        TranscribeStage(),
        ClipSelectorStage(),
        EditorStage(),
        SubtitleBurnerStage()
    ]
    
    pipeline = Pipeline(stages)
    result = pipeline.run(job)
    
    if result.status == "completed":
        print(f"\n{'='*50}")
        print(f"✅ SUCCESS! {len(result.exported_files)} clips generated")
        print(f"{'='*50}")
        print(f"Location: {settings.OUTPUT_DIR.absolute()}")
        print(f"\nGenerated files:")
        for i, f in enumerate(result.exported_files, 1):
            filename = os.path.basename(f)
            print(f"  {i}. {filename}")
        print(f"{'='*50}")
    else:
        print(f"\n❌ Failed: {result.error_message}")

if __name__ == "__main__":
    main()