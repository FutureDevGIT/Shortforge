import yt_dlp
import os
from shortforge.pipeline.base_stage import BaseStage
from shortforge.models import VideoJob
from shortforge.logger_config import logger
from shortforge.config import settings

class DownloadStage(BaseStage):
    def execute(self, job: VideoJob) -> VideoJob:
        logger.info(f"Downloading video from: {job.url}")
        
        job_work_dir = settings.WORK_DIR / job.id
        os.makedirs(job_work_dir, exist_ok=True)
        
        # Force highest quality download (1080p, 1440p, or 4K if available)
        # Merge best video + best audio into MP4
        ydl_opts = {
            'format': 'bestvideo[height<=2160][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=2160]+bestaudio/best[height<=2160]/best',
            'outtmpl': str(job_work_dir / 'video.%(ext)s'),
            'merge_output_format': 'mp4',
            'writethumbnail': False,
            'noplaylist': True,
            'quiet': False,
            # Get best quality from android client
            'extractor_args': {
                'youtube': {
                    'player_client': ['android_vr', 'android'],  # Higher quality streams
                    'player_skip': ['webpage', 'config', 'js'],
                }
            },
            'postprocessors': [{
                'key': 'FFmpegVideoConvertor',
                'preferedformat': 'mp4',
            }],
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                logger.info("Fetching highest quality video...")
                info = ydl.extract_info(job.url, download=True)
                
                # Get actual downloaded file
                video_path = ydl.prepare_filename(info)
                
                # Handle merged files
                if not os.path.exists(video_path):
                    video_path = video_path.replace('.webm', '.mp4').replace('.mkv', '.mp4')
                
                # Verify file exists
                if not os.path.exists(video_path):
                    # Fallback: find any video file in workdir
                    for f in os.listdir(job_work_dir):
                        if f.endswith(('.mp4', '.webm', '.mkv')):
                            video_path = str(job_work_dir / f)
                            break
                
                # Get actual resolution
                actual_width = info.get('width', 0)
                actual_height = info.get('height', 0)
                
                job.metadata = {
                    "title": info.get('title', 'Unknown'),
                    "duration": info.get('duration', 0),
                    "uploader": info.get('uploader', 'Unknown'),
                    "downloaded_resolution": f"{actual_width}x{actual_height}",
                    "format_id": info.get('format_id', 'unknown'),
                }
                
                job.video_path = video_path
                logger.info(f"✓ Downloaded: {video_path}")
                logger.info(f"✓ Resolution: {actual_width}x{actual_height}")
                
                if actual_height < 720:
                    logger.warning(f"⚠️ Low quality source ({actual_height}p). Video may be pixelated when upscaled.")
                
        except Exception as e:
            logger.error(f"Download failed: {str(e)}")
            raise
        
        return job