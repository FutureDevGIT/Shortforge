import random
from shortforge.pipeline.base_stage import BaseStage
from shortforge.models import VideoJob, SelectedClip, ClipScore
from shortforge.logger_config import logger
from shortforge.config import settings

class ClipSelectorStage(BaseStage):
    def execute(self, job: VideoJob) -> VideoJob:
        if not job.transcript:
            raise ValueError("No transcript available for analysis.")
            
        logger.info("Analyzing transcript for viral clips...")
        
        if len(job.transcript) == 0:
            logger.warning("Transcript is empty. Cannot select clips.")
            return job

        # Calculate video duration
        video_duration = job.transcript[-1].end
        logger.info(f"Video duration: {video_duration:.2f} seconds")

        # Score each segment based on content analysis
        scored_segments = []
        for i, segment in enumerate(job.transcript):
            # Improved scoring: longer segments with more content score higher
            length_score = min(segment.end - segment.start, 10) / 10  # Max 10s bonus
            content_score = len(segment.text.split()) / 20  # Words per segment
            
            # Mock AI score with some randomness but weighted by content
            base_score = random.uniform(0.4, 0.9)
            final_score = min(0.99, base_score + length_score * 0.1 + content_score * 0.1)
            
            scored_segments.append({
                "index": i,
                "score": final_score,
                "segment": segment
            })
        
        # Sort by score (highest first)
        scored_segments.sort(key=lambda x: x["score"], reverse=True)
        
        # Select clips ensuring no overlaps and reasonable duration
        selected_clips = []
        used_ranges = []  # Track used time ranges to avoid overlaps
        
        max_clips = min(5, len(scored_segments))
        
        for item in scored_segments:
            if len(selected_clips) >= max_clips:
                break
                
            segment = item["segment"]
            
            # Target duration: 15-45 seconds for viral clips
            target_duration = random.randint(15, 45)
            
            # Calculate clip bounds
            clip_start = segment.start
            clip_end = min(clip_start + target_duration, video_duration)
            
            # Ensure minimum duration
            if clip_end - clip_start < 10:
                continue
            
            # Check for overlap with existing clips
            overlaps = False
            for used_start, used_end in used_ranges:
                if not (clip_end <= used_start or clip_start >= used_end):
                    overlaps = True
                    break
            
            if overlaps:
                continue
            
            # Build full text from all segments in this time range
            clip_texts = []
            for seg in job.transcript:
                if seg.start >= clip_start and seg.end <= clip_end:
                    clip_texts.append(seg.text)
            
            full_text = " ".join(clip_texts) if clip_texts else segment.text
            
            # Create clip
            clip = SelectedClip(
                start_time=clip_start,
                end_time=clip_end,
                text=full_text[:200] + "..." if len(full_text) > 200 else full_text,
                score=ClipScore(
                    emotion=item["score"],
                    curiosity=item["score"],
                    energy=item["score"],
                    virality=item["score"],
                    final_score=item["score"]
                ),
                reason=f"AI selected: {len(clip_texts)} segments, duration {clip_end-clip_start:.1f}s"
            )
            
            selected_clips.append(clip)
            used_ranges.append((clip_start, clip_end))
            
            logger.info(f"Selected clip {len(selected_clips)}: {clip_start:.1f}s - {clip_end:.1f}s "
                       f"(duration: {clip_end-clip_start:.1f}s, score: {item['score']:.2f})")

        # Fallback if no clips selected
        if not selected_clips and video_duration > 15:
            logger.info("Using fallback: creating clip from middle of video")
            mid = video_duration / 2
            selected_clips.append(SelectedClip(
                start_time=max(0, mid - 20),
                end_time=min(video_duration, mid + 20),
                text="Fallback clip from video center",
                score=ClipScore(emotion=0.5, curiosity=0.5, energy=0.5, virality=0.5, final_score=0.5),
                reason="Fallback selection"
            ))

        job.selected_clips = selected_clips
        logger.info(f"Successfully selected {len(selected_clips)} clips for processing.")
        return job