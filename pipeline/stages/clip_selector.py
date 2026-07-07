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

        # Score each segment based on content heuristics
        scored_segments = []
        for i, segment in enumerate(job.transcript):
            # Content-based scoring (no AI needed)
            text = segment.text.lower()
            score = 0.5  # Base score
            
            # Boost score for engaging content indicators
            engaging_words = ['amazing', 'incredible', 'shocking', 'secret', 'truth', 
                            'never', 'always', 'best', 'worst', 'most', 'money',
                            'free', 'hack', 'tip', 'trick', 'learn', 'discover']
            
            for word in engaging_words:
                if word in text:
                    score += 0.15
            
            # Longer segments with substance score higher
            word_count = len(segment.text.split())
            if 10 <= word_count <= 50:
                score += 0.1
            
            # Questions create engagement
            if '?' in segment.text:
                score += 0.1
            
            # Cap at 0.95
            score = min(0.95, score + random.uniform(0, 0.1))
            
            scored_segments.append({
                "index": i,
                "score": score,
                "segment": segment
            })
        
        # Sort by score (highest first)
        scored_segments.sort(key=lambda x: x["score"], reverse=True)
        
        # Select clips ensuring no overlaps
        selected_clips = []
        used_ranges = []
        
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
                reason=f"Heuristic score: {len(clip_texts)} segments, {clip_end-clip_start:.1f}s"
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