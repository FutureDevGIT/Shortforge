from abc import ABC, abstractmethod
from shortforge.logger_config import logger
from shortforge.models import JobStatus, VideoJob


class BaseStage(ABC):

    @property
    def name(self) -> str:
        return self.__class__.__name__

    def run(self, job: VideoJob) -> VideoJob:
        """
        Template method — pipeline calls this, not execute() directly.
        Handles lifecycle hooks and error state automatically.
        """
        logger.info(f"[{self.name}] Starting...")
        try:
            result = self.execute(job)
            self.on_success(result)
            logger.info(f"[{self.name}] Completed.")
            return result
        except Exception as e:
            self.on_failure(job, e)
            raise  # on_failure re-raises, but explicit is clearer

    @abstractmethod
    def execute(self, job: VideoJob) -> VideoJob:
        """Stage logic — implement in subclass."""
        ...

    def on_success(self, job: VideoJob) -> None:
        """Override in subclass to add post-success behaviour."""
        pass

    def on_failure(self, job: VideoJob, error: Exception) -> None:
        """Override in subclass to add custom failure handling."""
        job.status = JobStatus.FAILED
        job.error_message = str(error)
        logger.error(f"[{self.name}] Failed: {error}")