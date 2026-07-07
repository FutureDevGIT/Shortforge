import subprocess
import os
from pathlib import Path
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
        
        for i, clip_dir in enumerate(job.exported_files):
            if i >= len(job.selected_clips):
                break
                
            clip = job.selected_clips[i]
            clip_num = i + 1
            
            # Paths based on directory structure
            clip_path = Path(clip_dir) / "video.mp4"
            ass_path = Path(clip_dir) / "subtitles.ass"
            output_path = Path(clip_dir) / "video_subtitled.mp4"
            
            ass_content = self._generate_ass_for_clip(clip, job.transcript)
            
            with open(ass_path, 'w', encoding='utf-8') as f:
                f.write(ass_content)
            
            # Escape path for FFmpeg
            ass_path_escaped = str(ass_path).replace('\\', '/').replace(':', '\\:')
            
            cmd = [
                'ffmpeg',
                '-i', str(clip_path),
                '-vf', f"ass='{ass_path_escaped}'",
                '-c:v', 'libx264',
                '-preset', 'fast',
                '-crf', '18',
                '-c:a', 'copy',
                '-y', str(output_path)
            ]
            
            try:
                result = subprocess.run(cmd, check=True, capture_output=True, text=True)
                
                # Replace original with subtitled version
                os.remove(clip_path)
                os.rename(output_path, clip_path)
                os.remove(ass_path)
                
                final_outputs.append(clip_dir)
                logger.info(f"✓ Subtitles burned for clip {clip_num}")
            except subprocess.CalledProcessError as e:
                logger.error(f"Subtitle burn failed: {e.stderr[:500]}")
                final_outputs.append(clip_dir)
        
        job.exported_files = final_outputs
        return job
    
    def _generate_ass_for_clip(self, clip, transcript):
        """Generate ASS format subtitles centered for 1080x1920 vertical video."""
        
        header = """[Script Info]
Title: ShortForge Vertical
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,80,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,6,0,5,100,100,960,1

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
                    
                    words = text.split()
                    if len(words) > 6:
                        mid = len(words) // 2
                        text = ' '.join(words[:mid]) + '\\N' + ' '.join(words[mid:])
                    
                    events.append(f"Dialogue: 0,{start_str},{end_str},Default,,0,0,0,,{text}")
        
        return header + '\n'.join(events)
    
    def _to_ass_time(self, seconds):
        """Convert seconds to ASS time format."""
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        cs = int((seconds % 1) * 100)
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"