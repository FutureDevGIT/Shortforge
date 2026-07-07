from shortforge.models import VideoJob, JobStatus  
from shortforge.logger_config import logger  
from datetime import datetime  
  
class Pipeline:  
    def __init__(self, stages):  
        self.stages = stages  
        self.logger = logger  
  
    def run(self, job: VideoJob):  
        self.logger.info(f"Starting pipeline for job {job.id}")  
        job.status = JobStatus.PROCESSING  
          
        try:  
            for stage in self.stages:  
                self.logger.info(f"Executing stage: {stage.__class__.__name__}")  
                try:  
                    job = stage.execute(job)  
                except Exception as e:  
                    stage.on_failure(job, e)  
                    self.logger.error(f"Stage {stage.__class__.__name__} failed: {e}")  
                    raise  
              
            job.status = JobStatus.COMPLETED  
            job.completed_at = datetime.now()  
            self.logger.info(f"Pipeline completed successfully for job {job.id}")  
              
        except Exception as e:  
            job.status = JobStatus.FAILED  
            job.error_message = str(e)  
            self.logger.error(f"Pipeline failed for job {job.id}: {e}")  
              
        return job  