import subprocess
from shortforge.pipeline.base_stage import BaseStage
from shortforge.models import VideoJob
from shortforge.logger_config import logger
from shortforge.config import settings
import os

class EditorStage(BaseStage):
    def execute(self, job: VideoJob) -> VideoJob:
        if not job.selected_clips:
            raise ValueError("No clips selected for editing.")
        if not job.video_path:
            raise ValueError("Source video missing.")
            
        logger.info("Starting video editing with MAXIMUM QUALITY...")
        
        # Create base output directory for this job
        job_output_dir = settings.OUTPUT_DIR / f"job_{job.id[:8]}"
        os.makedirs(job_output_dir, exist_ok=True)
        
        # Get source video info
        probe_cmd = ['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                   '-show_entries', 'stream=width,height,bit_rate',
                   '-of', 'csv=p=0', job.video_path]
        
        try:
            probe_result = subprocess.run(probe_cmd, capture_output=True, text=True, check=True)
            parts = probe_result.stdout.strip().split(',')
            src_width, src_height = int(parts[0]), int(parts[1])
            src_bitrate = parts[2] if len(parts) > 2 else 'unknown'
            logger.info(f"Source: {src_width}x{src_height} @ {src_bitrate}bps")
        except Exception as e:
            logger.warning(f"Probe failed: {e}")
            src_width, src_height = 1920, 1080
        
        output_clips = []
        
        for i, clip in enumerate(job.selected_clips):
            clip_num = i + 1
            
            # Create individual directory for each clip
            clip_dir = job_output_dir / f"clip_{clip_num:02d}"
            os.makedirs(clip_dir, exist_ok=True)
            
            # Simple filename inside the directory
            output_filename = str(clip_dir / "video.mp4")
            
            duration = clip.end_time - clip.start_time
            
            # Target: True 1080p vertical (1080x1920)
            out_width, out_height = 1080, 1920
            
            # Calculate crop for 9:16 from source
            if src_width / src_height > 9/16:  # Landscape
                crop_height = src_height
                crop_width = int(src_height * 9 / 16)
                crop_x = (src_width - crop_width) // 2
                crop_y = 0
            else:  # Portrait or square
                crop_width = src_width
                crop_height = int(src_width * 16 / 9)
                crop_x = 0
                crop_y = (src_height - crop_height) // 2
            
            # Ensure even dimensions
            crop_width &= ~1
            crop_height &= ~1
            crop_x &= ~1
            crop_y &= ~1
            
            # Clamp values
            crop_width = max(2, min(crop_width, src_width))
            crop_height = max(2, min(crop_height, src_height))
            crop_x = max(0, min(crop_x, src_width - crop_width))
            crop_y = max(0, min(crop_y, src_height - crop_height))
            
            logger.info(f"Clip {clip_num}: {crop_width}x{crop_height} crop → {out_width}x{out_height}")
            
            # ULTRA HIGH QUALITY filter chain
            filter_chain = (
                f"crop={crop_width}:{crop_height}:{crop_x}:{crop_y},"
                f"scale={out_width}:{out_height}:flags=lanczos:force_original_aspect_ratio=disable,"
                f"unsharp=5:5:1.0:5:5:0.5,"
                f"eq=contrast=1.05:saturation=1.1,"
                f"format=yuv420p"
            )
            
            # Calculate target bitrate
            target_bitrate = "10M"
            if src_height >= 2160:
                target_bitrate = "20M"
            elif src_height >= 1440:
                target_bitrate = "15M"
            elif src_height >= 1080:
                target_bitrate = "12M"
            
            cmd = [
                'ffmpeg',
                '-ss', str(clip.start_time),
                '-i', job.video_path,
                '-t', str(duration),
                '-vf', filter_chain,
                '-c:v', 'libx264',
                '-preset', 'slow',
                '-crf', '18',
                '-maxrate', target_bitrate,
                '-bufsize', '20M',
                '-pix_fmt', 'yuv420p',
                '-movflags', '+faststart',
                '-c:a', 'aac',
                '-b:a', '256k',
                '-ar', '48000',
                '-y', output_filename
            ]
            
            logger.info(f"Encoding clip {clip_num} at {target_bitrate} bitrate...")
            
            try:
                result = subprocess.run(cmd, check=True, capture_output=True, text=True)
                
                if os.path.exists(output_filename):
                    size_mb = os.path.getsize(output_filename) / (1024*1024)
                    logger.info(f"✓ Clip {clip_num} complete: {size_mb:.1f} MB → {clip_dir}")
                    output_clips.append(str(clip_dir))  # Store directory path
                else:
                    raise Exception("Output file not created")
                    
            except subprocess.CalledProcessError as e:
                logger.error(f"FFmpeg failed: {e.stderr[:1000]}")
                raise
        
        job.exported_files = output_clips
        logger.info(f"Editing complete: {len(output_clips)} clips in separate directories")
        return job