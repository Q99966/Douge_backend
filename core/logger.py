import logging
import sys

# Configure logging to output to both console and a file for persistence
def setup_logger(name: str = "douge_backend"):
    # Clear any existing loggers with the same name to avoid duplicate handlers during reload
    existing_logger = logging.getLogger(name)
    if existing_logger.hasHandlers():
        existing_logger.handlers.clear()

    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False # Don't send logs to root logger which might be configured differently by uvicorn

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG)
    
    # Format
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
    )
    console_handler.setFormatter(formatter)
    
    logger.addHandler(console_handler)
    
    logger.info(f"Logger '{name}' initialized successfully at DEBUG level.")
    return logger

logger = setup_logger()
