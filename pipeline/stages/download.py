import yt_dlp
import os
import time
import random
from shortforge.pipeline.base_stage import BaseStage
from shortforge.models import VideoJob
from shortforge.logger_config import logger
from shortforge.config import settings

class DownloadStage(BaseStage):
    def execute(self, job: VideoJob) -> VideoJob:
        logger.info(f"Downloading video from: {job.url}")
        
        job_work_dir = settings.WORK_DIR / job.id
        os.makedirs(job_work_dir, exist_ok=True)
        
        output_path = str(job_work_dir / 'video.mp4')
        
        # Multiple configurations with different strategies
        configs = [
            # Config 1: Use iOS client (often bypasses bot detection)
            {
                'format': 'best[height<=1080]/best',
                'outtmpl': output_path,
                'merge_output_format': 'mp4',
                'noplaylist': True,
                'quiet': False,
                'no_warnings': False,
                'retries': 10,
                'fragment_retries': 10,
                'skip_unavailable_fragments': True,
                'extractor_args': {
                    'youtube': {
                        'player_client': ['ios', 'web'],  # iOS client often works
                        'player_skip': ['webpage', 'config', 'js'],
                    }
                },
                'headers': {
                    'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1',
                },
            },
            # Config 2: Standard with age gate bypass
            {
                'format': 'best[height<=720]/best',
                'outtmpl': output_path,
                'merge_output_format': 'mp4',
                'noplaylist': True,
                'quiet': True,
                'retries': 10,
                'age_limit': 25,  # Bypass age restrictions
                'geo_bypass': True,
                'extractor_args': {
                    'youtube': {
                        'player_client': ['android'],
                    }
                },
            },
            # Config 3: Lowest quality but most reliable
            {
                'format': 'worst[height>=360]/best[height<=480]',
                'outtmpl': output_path,
                'noplaylist': True,
                'quiet': True,
                'retries': 5,
            },
            # Config 4: Last resort - just get anything
            {
                'format': 'best',
                'outtmpl': output_path,
                'noplaylist': True,
                'quiet': True,
            }
        ]
        
        last_error = None
        
        for attempt, config in enumerate(configs, 1):
            logger.info(f"Download attempt {attempt}/{len(configs)}...")
            
            # Add random delay to avoid rate limiting
            if attempt > 1:
                delay = random.uniform(2, 5)
                logger.info(f"Waiting {delay:.1f}s before retry...")
                time.sleep(delay)
            
            try:
                with yt_dlp.YoutubeDL(config) as ydl:
                    # Extract info first (no download)
                    logger.info("Extracting video info...")
                    info = ydl.extract_info(job.url, download=True)
                    
                    # Verify file exists
                    if not os.path.exists(output_path):
                        # Check for alternative extensions
                        for ext in ['.webm', '.mkv', '.mp4']:
                            alt_path = output_path.replace('.mp4', ext)
                            if os.path.exists(alt_path):
                                output_path = alt_path
                                break
                    
                    if not os.path.exists(output_path):
                        raise FileNotFoundError("Downloaded file not found")
                    
                    # Get actual resolution
                    width = info.get('width', 0) or 0
                    height = info.get('height', 0) or 0
                    
                    job.metadata = {
                        "title": info.get('title', 'Unknown'),
                        "duration": info.get('duration', 0),
                        "uploader": info.get('uploader', 'Unknown'),
                        "downloaded_resolution": f"{width}x{height}",
                        "format_id": info.get('format_id', 'unknown'),
                    }
                    
                    job.video_path = output_path
                    
                    file_size = os.path.getsize(output_path) / (1024*1024)
                    logger.info(f"✓ Downloaded: {width}x{height}, {file_size:.1f} MB")
                    
                    if height < 720:
                        logger.warning(f"⚠️ Low resolution ({height}p). Quality may be limited.")
                    
                    return job
                    
            except Exception as e:
                last_error = str(e)
                logger.warning(f"Attempt {attempt} failed: {last_error[:100]}")
                continue
        
        # All attempts failed
        raise Exception(f"All download attempts failed. Last error: {last_error}")