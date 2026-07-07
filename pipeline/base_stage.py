from abc import ABC, abstractmethod
from shortforge.models import VideoJob

class BaseStage(ABC):
    """Base class for all pipeline stages."""

    @abstractmethod
    def execute(self, job: VideoJob) -> VideoJob:
        """Execute the stage logic."""
        pass

    def on_success(self, job: VideoJob):
        """Hook for successful execution."""
        pass

    def on_failure(self, job: VideoJob, error: Exception):
        """Hook for failed execution."""
        job.status = "failed"
        job.error_message = str(error)
        raise error