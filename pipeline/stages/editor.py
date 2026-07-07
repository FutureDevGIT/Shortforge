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
        
        os.makedirs(settings.OUTPUT_DIR, exist_ok=True)
        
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
            clip_num = f"{i+1:02d}"
            output_filename = str(settings.OUTPUT_DIR / f"clip_{clip_num}.mp4")
            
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
            crop_width &= ~1  # Round down to even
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
                f"scale={out_width}:{out_height}:flags=lanczos:force_original_aspect_ratio=disable,"  # High quality upscale
                f"unsharp=5:5:1.0:5:5:0.5,"  # Sharpening
                f"eq=contrast=1.05:saturation=1.1,"  # Slight color enhancement
                f"format=yuv420p"
            )
            
            # Calculate target bitrate based on source quality
            # Aim for 8-12 Mbps for 1080p vertical
            target_bitrate = "10M"
            if src_height >= 2160:  # 4K source
                target_bitrate = "20M"
            elif src_height >= 1440:  # 2K source
                target_bitrate = "15M"
            elif src_height >= 1080:  # 1080p source
                target_bitrate = "12M"
            
            cmd = [
                'ffmpeg',
                '-ss', str(clip.start_time),
                '-i', job.video_path,
                '-t', str(duration),
                '-vf', filter_chain,
                '-c:v', 'libx264',
                '-preset', 'veryslow',      # Maximum compression quality
                '-crf', '17',               # Near-lossless (lower = better)
                '-maxrate', target_bitrate,
                '-bufsize', '20M',
                '-pix_fmt', 'yuv420p',
                '-movflags', '+faststart',
                '-c:a', 'aac',
                '-b:a', '256k',             # High quality audio
                '-ar', '48000',             # Standard audio rate
                '-y', output_filename
            ]
            
            logger.info(f"Encoding clip {clip_num} at {target_bitrate} bitrate...")
            
            try:
                result = subprocess.run(cmd, check=True, capture_output=True, text=True)
                
                # Verify output file
                if os.path.exists(output_filename):
                    size_mb = os.path.getsize(output_filename) / (1024*1024)
                    logger.info(f"✓ Clip {clip_num} complete: {size_mb:.1f} MB")
                    output_clips.append(output_filename)
                else:
                    raise Exception("Output file not created")
                    
            except subprocess.CalledProcessError as e:
                logger.error(f"FFmpeg failed: {e.stderr[:1000]}")
                raise
        
        job.exported_files = output_clips
        logger.info(f"All clips complete: {len(output_clips)} files at 1080p")
        return job