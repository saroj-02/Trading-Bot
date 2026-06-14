import logging
import sys

def setup_logger(log_file="trading_bot.log", level=logging.INFO):
    """
    Sets up a logger that logs to both a file and the console.
    """
    logger = logging.getLogger("trading_bot")
    logger.setLevel(level)
    
    # Prevent adding handlers multiple times if setup_logger is called again
    if not logger.handlers:
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        
        # File handler
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        
        # Console handler (for debug/info, we will rely on Typer/Rich for UI, 
        # but this is useful for raw logs)
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.WARNING) # Only warnings/errors to standard console by default
        console_handler.setFormatter(formatter)
        
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
    return logger

logger = setup_logger()
