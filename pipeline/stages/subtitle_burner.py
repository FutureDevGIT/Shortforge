import subprocess
import os
from shortforge.pipeline.base_stage import BaseStage
from shortforge.models import VideoJob
from shortforge.logger_config import logger

class SubtitleBurnerStage(BaseStage):
    def execute(self, job: VideoJob) -> VideoJob:
        if not job.exported_files:
            raise ValueError("No video files to add subtitles to.")
        if not job.transcript:
            logger.warning("No transcript available, skipping subtitles")
            return job
            
        logger.info("Burning subtitles into videos...")
        
        final_outputs = []
        
        for i, video_path in enumerate(job.exported_files):
            if i >= len(job.selected_clips):
                break
                
            clip = job.selected_clips[i]
            
            # Sequential naming matches editor output
            clip_num = f"{i+1:02d}"
            ass_path = video_path.replace(f'clip_{clip_num}.mp4', f'clip_{clip_num}.ass')
            output_path = video_path.replace('.mp4', '_subtitled.mp4')
            
            ass_content = self._generate_ass_for_clip(clip, job.transcript)
            
            with open(ass_path, 'w', encoding='utf-8') as f:
                f.write(ass_content)
            
            # Escape path for FFmpeg
            ass_path_escaped = ass_path.replace('\\', '/').replace(':', '\\:')
            
            cmd = [
                'ffmpeg',
                '-i', video_path,
                '-vf', f"ass='{ass_path_escaped}'",
                '-c:v', 'libx264',
                '-preset', 'fast',
                '-crf', '18',
                '-c:a', 'copy',
                '-y', output_path
            ]
            
            try:
                result = subprocess.run(cmd, check=True, capture_output=True, text=True)
                final_outputs.append(output_path)
                
                # Cleanup intermediate files
                os.remove(video_path)
                os.remove(ass_path)
                
                logger.info(f"✓ Subtitles burned for clip {clip_num}")
            except subprocess.CalledProcessError as e:
                logger.error(f"Subtitle burn failed: {e.stderr[:500]}")
                final_outputs.append(video_path)
        
        job.exported_files = final_outputs
        return job
    
    def _generate_ass_for_clip(self, clip, transcript):
        """Generate ASS format subtitles optimized for 1080x1920 vertical video."""
        
        # Larger font for 1080p vertical
        header = """[Script Info]
Title: ShortForge
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,72,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,6,0,2,40,40,500,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        
        events = []
        
        for seg in transcript:
            if seg.end >= clip.start_time and seg.start <= clip.end_time:
                start = max(0, seg.start - clip.start_time)
                end = min(clip.end_time - clip.start_time, seg.end - clip.start_time)
                
                if end > start:
                    start_str = self._to_ass_time(start)
                    end_str = self._to_ass_time(end)
                    
                    text = seg.text.strip().replace('\\', '\\\\').replace('{', '\\{').replace('}', '\\}')
                    
                    events.append(f"Dialogue: 0,{start_str},{end_str},Default,,0,0,0,,{text}")
        
        return header + '\n'.join(events)
    
    def _to_ass_time(self, seconds):
        """Convert seconds to ASS time format."""
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        cs = int((seconds % 1) * 100)
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"