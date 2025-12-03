"""
Logging Configuration for News Collection System
Provides structured logging with file rotation and multiple handlers
"""

import logging
import logging.handlers
from pathlib import Path
from datetime import datetime
from typing import Optional


def setup_logger(
    name: str = 'news_collector',
    log_level: str = 'INFO',
    log_dir: Optional[str] = None,
    console_output: bool = True,
    file_output: bool = True,
    max_bytes: int = 10 * 1024 * 1024,  # 10MB
    backup_count: int = 5
) -> logging.Logger:
    """
    Configure and return a logger with file and console handlers
    
    Args:
        name: Logger name
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_dir: Directory for log files (default: ./logs)
        console_output: Enable console logging
        file_output: Enable file logging
        max_bytes: Maximum log file size before rotation
        backup_count: Number of backup files to keep
        
    Returns:
        Configured logger instance
    """
    # Get logger
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    
    # Remove existing handlers to avoid duplicates
    logger.handlers.clear()
    
    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Console handler
    if console_output:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    
    # File handler with rotation
    if file_output:
        if log_dir is None:
            log_dir = Path(__file__).parent.parent / 'logs'
        else:
            log_dir = Path(log_dir)
        
        # Create log directory
        log_dir.mkdir(parents=True, exist_ok=True)
        
        # Main log file
        log_file = log_dir / f'{name}.log'
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        
        # Error log file (separate file for errors only)
        error_log_file = log_dir / f'{name}_errors.log'
        error_handler = logging.handlers.RotatingFileHandler(
            error_log_file,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding='utf-8'
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(formatter)
        logger.addHandler(error_handler)
    
    logger.info(f"Logger '{name}' configured (level: {log_level})")
    return logger


def setup_collection_logger(log_dir: Optional[str] = None) -> logging.Logger:
    """
    Setup logger specifically for news collection
    
    Args:
        log_dir: Log directory path
        
    Returns:
        Configured logger
    """
    return setup_logger(
        name='news_collection',
        log_level='INFO',
        log_dir=log_dir,
        console_output=True,
        file_output=True
    )


def setup_scraping_logger(log_dir: Optional[str] = None) -> logging.Logger:
    """
    Setup logger specifically for web scraping
    
    Args:
        log_dir: Log directory path
        
    Returns:
        Configured logger
    """
    return setup_logger(
        name='web_scraping',
        log_level='DEBUG',
        log_dir=log_dir,
        console_output=True,
        file_output=True
    )


def setup_nlp_logger(log_dir: Optional[str] = None) -> logging.Logger:
    """
    Setup logger for NLP pipeline
    
    Args:
        log_dir: Log directory path
        
    Returns:
        Configured logger
    """
    return setup_logger(
        name='nlp_pipeline',
        log_level='INFO',
        log_dir=log_dir,
        console_output=True,
        file_output=True
    )


class CollectionMetrics:
    """
    Track and log collection metrics
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """
        Initialize metrics tracker
        
        Args:
            logger: Logger instance
        """
        self.logger = logger or logging.getLogger(__name__)
        self.reset()
    
    def reset(self):
        """Reset all metrics"""
        self.start_time = datetime.utcnow()
        self.articles_collected = 0
        self.articles_processed = 0
        self.articles_stored = 0
        self.duplicates_filtered = 0
        self.errors = 0
        self.sources_attempted = 0
        self.sources_successful = 0
        self.by_language = {}
        self.by_source = {}
    
    def record_collection(
        self, 
        source: str, 
        language: str, 
        count: int,
        success: bool = True
    ):
        """
        Record collection from a source
        
        Args:
            source: Source name
            language: Language code
            count: Number of articles collected
            success: Whether collection succeeded
        """
        self.sources_attempted += 1
        if success:
            self.sources_successful += 1
            self.articles_collected += count
            
            # Track by language
            if language not in self.by_language:
                self.by_language[language] = 0
            self.by_language[language] += count
            
            # Track by source
            if source not in self.by_source:
                self.by_source[source] = 0
            self.by_source[source] += count
        else:
            self.errors += 1
        
        self.logger.info(
            f"Collection from {source} ({language}): "
            f"{count} articles (success: {success})"
        )
    
    def record_processing(self, processed: int, stored: int, duplicates: int):
        """
        Record processing results
        
        Args:
            processed: Articles processed
            stored: Articles stored in database
            duplicates: Duplicates filtered
        """
        self.articles_processed += processed
        self.articles_stored += stored
        self.duplicates_filtered += duplicates
        
        self.logger.info(
            f"Processed {processed} articles: "
            f"{stored} stored, {duplicates} duplicates filtered"
        )
    
    def get_summary(self) -> dict:
        """
        Get metrics summary
        
        Returns:
            Dictionary with all metrics
        """
        duration = (datetime.utcnow() - self.start_time).total_seconds()
        
        return {
            'duration_seconds': round(duration, 2),
            'articles_collected': self.articles_collected,
            'articles_processed': self.articles_processed,
            'articles_stored': self.articles_stored,
            'duplicates_filtered': self.duplicates_filtered,
            'errors': self.errors,
            'sources_attempted': self.sources_attempted,
            'sources_successful': self.sources_successful,
            'success_rate': (
                round(self.sources_successful / self.sources_attempted * 100, 2)
                if self.sources_attempted > 0 else 0
            ),
            'by_language': self.by_language,
            'by_source': self.by_source,
            'articles_per_second': (
                round(self.articles_collected / duration, 2)
                if duration > 0 else 0
            )
        }
    
    def log_summary(self):
        """Log complete metrics summary"""
        summary = self.get_summary()
        
        self.logger.info("=" * 60)
        self.logger.info("COLLECTION SUMMARY")
        self.logger.info("=" * 60)
        self.logger.info(f"Duration: {summary['duration_seconds']}s")
        self.logger.info(f"Articles collected: {summary['articles_collected']}")
        self.logger.info(f"Articles stored: {summary['articles_stored']}")
        self.logger.info(f"Duplicates filtered: {summary['duplicates_filtered']}")
        self.logger.info(f"Sources: {summary['sources_successful']}/{summary['sources_attempted']}")
        self.logger.info(f"Success rate: {summary['success_rate']}%")
        self.logger.info(f"Rate: {summary['articles_per_second']} articles/sec")
        self.logger.info(f"By language: {summary['by_language']}")
        self.logger.info("=" * 60)


if __name__ == '__main__':
    # Test logging setup
    logger = setup_collection_logger()
    
    logger.debug("This is a debug message")
    logger.info("This is an info message")
    logger.warning("This is a warning")
    logger.error("This is an error")
    
    # Test metrics
    metrics = CollectionMetrics(logger)
    metrics.record_collection("Test Source", "en", 10, True)
    metrics.record_processing(10, 8, 2)
    metrics.log_summary()
