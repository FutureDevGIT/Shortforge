from loguru import logger
import sys

def setup_logger(level: str):
    logger.remove()
    logger.add(
        sys.stdout,
        level=level,
        format="<green>{time:HH:mm:ss}</green> | <level>{level}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>"  
    )
    logger.add("shortforge.log", rotation="10 MB", level=level)
    return logger