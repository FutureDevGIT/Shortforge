import time
from datetime import datetime

from shortforge.logger_config import logger
from shortforge.models import JobStatus, VideoJob


class Pipeline:
    def __init__(self, stages: list):
        self.stages = stages

    def run(self, job: VideoJob) -> VideoJob:
        logger.info(f"Pipeline starting — job {job.id}")
        job.status = JobStatus.PROCESSING

        try:
            for stage in self.stages:
                start = time.perf_counter()
                job = stage.run(job)   # BaseStage.run() handles hooks + logging
                elapsed = time.perf_counter() - start
                logger.info(f"[{stage.name}] completed in {elapsed:.1f}s")

            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.now()
            logger.info(f"Pipeline completed — job {job.id}")

        except Exception as e:
            job.status = JobStatus.FAILED
            job.error_message = str(e)
            logger.error(f"Pipeline failed — job {job.id}: {e}")
            raise  # let main.py decide how to surface this

        return job