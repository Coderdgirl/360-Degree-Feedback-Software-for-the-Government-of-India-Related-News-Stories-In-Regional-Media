"""
Collector Service
Orchestrates RSS feeds and web scraping for multilingual news collection
"""

import logging
from datetime import datetime
from typing import Dict, List, Any, Optional
import time

from .rss_collector import RSSCollector
from .web_scraper import WebScraper
from .deduplicator import Deduplicator

logger = logging.getLogger(__name__)


class CollectorService:
    """
    Main orchestrator for news collection
    Coordinates RSS feeds, web scraping, deduplication, and AI analysis
    """
    
    def __init__(
        self,
        feeds_file: str = None,
        scraping_sources_file: str = None,
        enable_rss: bool = True,
        enable_scraping: bool = True,
        enable_deduplication: bool = True
    ):
        """
        Initialize collector service
        
        Args:
            feeds_file: Path to RSS feeds YAML file
            scraping_sources_file: Path to scraping sources YAML file
            enable_rss: Enable RSS collection
            enable_scraping: Enable web scraping
            enable_deduplication: Enable duplicate filtering
        """
        self.enable_rss = enable_rss
        self.enable_scraping = enable_scraping
        self.enable_deduplication = enable_deduplication
        
        # Initialize collectors
        self.rss_collector = RSSCollector(feeds_file) if enable_rss else None
        self.web_scraper = WebScraper() if enable_scraping else None
        self.deduplicator = Deduplicator() if enable_deduplication else None
        
        # Load scraping sources
        self.scraping_sources = []
        if enable_scraping and scraping_sources_file:
            self.scraping_sources = self._load_scraping_sources(scraping_sources_file)
        
        # Collection statistics
        self.stats = {
            'total_collected': 0,
            'rss_articles': 0,
            'scraped_articles': 0,
            'duplicates_removed': 0,
            'failed_collections': 0,
            'last_collection': None
        }
        
        logger.info(
            f"Collector service initialized "
            f"(RSS: {enable_rss}, Scraping: {enable_scraping}, Dedup: {enable_deduplication})"
        )
    
    def _load_scraping_sources(self, path: str) -> List[Dict[str, Any]]:
        """Load web scraping sources from YAML file"""
        try:
            import yaml
            with open(path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f) or {}
                sources = data.get('sources', [])
                logger.info(f"Loaded {len(sources)} scraping sources from {path}")
                return sources
        except Exception as e:
            logger.error(f"Failed to load scraping sources: {e}")
            return []
    
    def collect_from_rss(
        self, 
        language_filter: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Collect articles from RSS feeds
        
        Args:
            language_filter: Optional language code to filter feeds
            
        Returns:
            List of collected articles
        """
        if not self.enable_rss or not self.rss_collector:
            logger.warning("RSS collection is disabled")
            return []
        
        logger.info("Starting RSS collection...")
        start_time = time.time()
        
        try:
            if language_filter:
                articles = self.rss_collector.collect_by_language(language_filter)
            else:
                articles = self.rss_collector.collect_all_feeds()
            
            elapsed = time.time() - start_time
            logger.info(
                f"RSS collection completed: {len(articles)} articles in {elapsed:.2f}s"
            )
            
            self.stats['rss_articles'] += len(articles)
            return articles
            
        except Exception as e:
            logger.error(f"RSS collection failed: {e}")
            self.stats['failed_collections'] += 1
            return []
    
    def collect_from_web(
        self,
        language_filter: Optional[str] = None,
        max_articles_per_source: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Collect articles via web scraping
        
        Args:
            language_filter: Optional language code to filter sources
            max_articles_per_source: Maximum articles to scrape per source
            
        Returns:
            List of scraped articles
        """
        if not self.enable_scraping or not self.web_scraper:
            logger.warning("Web scraping is disabled")
            return []
        
        if not self.scraping_sources:
            logger.warning("No scraping sources configured")
            return []
        
        logger.info("Starting web scraping...")
        start_time = time.time()
        
        # Filter sources by language if specified
        sources = self.scraping_sources
        if language_filter:
            sources = [s for s in sources if s.get('language') == language_filter]
        
        all_articles = []
        
        for source in sources:
            try:
                logger.info(f"Scraping: {source.get('name')}")
                articles = self.web_scraper.scrape_source(
                    source,
                    max_articles=max_articles_per_source
                )
                all_articles.extend(articles)
                
                # Be polite - wait between sources
                time.sleep(2)
                
            except Exception as e:
                logger.error(f"Failed to scrape {source.get('name')}: {e}")
                self.stats['failed_collections'] += 1
                continue
        
        elapsed = time.time() - start_time
        logger.info(
            f"Web scraping completed: {len(all_articles)} articles in {elapsed:.2f}s"
        )
        
        self.stats['scraped_articles'] += len(all_articles)
        return all_articles
    
    def collect_all(
        self,
        language_filter: Optional[str] = None,
        max_scraped_per_source: int = 20,
        deduplicate: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Collect from all sources (RSS + web scraping)
        
        Args:
            language_filter: Optional language filter
            max_scraped_per_source: Max articles per scraping source
            deduplicate: Apply deduplication
            
        Returns:
            Combined list of unique articles
        """
        logger.info(f"Starting full collection (language: {language_filter or 'all'})")
        collection_start = time.time()
        
        all_articles = []
        
        # Collect from RSS feeds
        if self.enable_rss:
            rss_articles = self.collect_from_rss(language_filter)
            all_articles.extend(rss_articles)
        
        # Collect from web scraping
        if self.enable_scraping:
            scraped_articles = self.collect_from_web(
                language_filter,
                max_scraped_per_source
            )
            all_articles.extend(scraped_articles)
        
        logger.info(f"Total collected: {len(all_articles)} articles before deduplication")
        
        # Deduplicate
        if deduplicate and self.enable_deduplication and self.deduplicator:
            original_count = len(all_articles)
            all_articles = self.deduplicator.filter_duplicates(
                all_articles,
                check_near_duplicates=True
            )
            duplicates_removed = original_count - len(all_articles)
            self.stats['duplicates_removed'] += duplicates_removed
            logger.info(f"Removed {duplicates_removed} duplicates")
        
        # Update stats
        self.stats['total_collected'] += len(all_articles)
        self.stats['last_collection'] = datetime.utcnow()
        
        elapsed = time.time() - collection_start
        logger.info(
            f"Collection completed: {len(all_articles)} unique articles in {elapsed:.2f}s"
        )
        
        return all_articles
    
    def collect_by_language(self, language: str, **kwargs) -> List[Dict[str, Any]]:
        """
        Collect articles for a specific language
        
        Args:
            language: Language code (en, hi, kn, etc.)
            **kwargs: Additional arguments for collect_all
            
        Returns:
            List of articles in specified language
        """
        return self.collect_all(language_filter=language, **kwargs)
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get collection statistics
        
        Returns:
            Dictionary with collection stats
        """
        stats = dict(self.stats)
        
        # Add configuration info
        stats['configuration'] = {
            'rss_enabled': self.enable_rss,
            'scraping_enabled': self.enable_scraping,
            'deduplication_enabled': self.enable_deduplication,
            'rss_feeds_count': len(self.rss_collector.feeds) if self.rss_collector else 0,
            'scraping_sources_count': len(self.scraping_sources)
        }
        
        # Add component stats
        if self.rss_collector:
            stats['rss_stats'] = self.rss_collector.get_feed_stats()
        
        if self.deduplicator:
            stats['deduplicator_stats'] = self.deduplicator.get_stats()
        
        return stats
    
    def reset_stats(self):
        """Reset collection statistics"""
        self.stats = {
            'total_collected': 0,
            'rss_articles': 0,
            'scraped_articles': 0,
            'duplicates_removed': 0,
            'failed_collections': 0,
            'last_collection': None
        }
        if self.deduplicator:
            self.deduplicator.reset()
        logger.info("Statistics reset")


if __name__ == '__main__':
    # Test collector service
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Initialize with sample paths (adjust as needed)
    service = CollectorService(
        feeds_file='../app/feeds.yaml',
        scraping_sources_file='../app/scraping_sources.yaml',
        enable_rss=True,
        enable_scraping=False,  # Disable scraping for quick test
        enable_deduplication=True
    )
    
    # Collect English news
    articles = service.collect_by_language('en')
    
    print(f"\nCollected {len(articles)} articles")
    print(f"\nStats: {service.get_stats()}")
    
    if articles:
        print(f"\nSample article:")
        print(f"Title: {articles[0]['title']}")
        print(f"Source: {articles[0]['source']}")
        print(f"Language: {articles[0]['language']}")
