"""
Modular News Collection System
Handles RSS feed parsing and web scraping for multilingual news collection
"""

from .web_scraper import WebScraper
from .rss_collector import RSSCollector
from .deduplicator import Deduplicator
from .collector_service import CollectorService
from .logger_config import setup_logger

__all__ = [
    'WebScraper',
    'RSSCollector', 
    'Deduplicator',
    'CollectorService',
    'setup_logger'
]
