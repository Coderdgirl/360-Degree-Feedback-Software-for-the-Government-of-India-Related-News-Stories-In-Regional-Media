"""
RSS Feed Collector Module
Handles RSS/Atom feed parsing for multilingual news sources
Integrates with existing feedparser infrastructure
"""

import logging
from datetime import datetime
from typing import Dict, List, Optional, Any

import feedparser
import yaml
from dateutil import parser as date_parser

logger = logging.getLogger(__name__)


class RSSCollector:
    """
    RSS feed collector for government news from regional sources
    Parses RSS/Atom feeds and extracts structured article data
    """
    
    def __init__(self, feeds_file: str = None):
        """
        Initialize RSS collector
        
        Args:
            feeds_file: Path to YAML file containing feed configurations
        """
        self.feeds_file = feeds_file
        self.feeds = self._load_feeds() if feeds_file else []
    
    def _load_feeds(self) -> List[Dict[str, Any]]:
        """
        Load RSS feed configurations from YAML file
        
        Returns:
            List of feed configurations
        """
        try:
            with open(self.feeds_file, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f) or {}
                feeds = data.get('feeds', [])
                logger.info(f"Loaded {len(feeds)} RSS feeds from {self.feeds_file}")
                return feeds
        except FileNotFoundError:
            logger.error(f"Feeds file not found: {self.feeds_file}")
            return []
        except Exception as e:
            logger.error(f"Error loading feeds file: {e}")
            return []
    
    def _parse_date(self, entry: Dict[str, Any]) -> Optional[datetime]:
        """
        Parse publication date from RSS entry
        Tries multiple date fields and formats
        
        Args:
            entry: RSS feed entry
            
        Returns:
            Parsed datetime or None
        """
        date_candidates = [
            entry.get('published'),
            entry.get('updated'),
            entry.get('pubDate'),
            entry.get('published_parsed'),
            entry.get('updated_parsed')
        ]
        
        for candidate in date_candidates:
            if not candidate:
                continue
            
            try:
                # Handle parsed time struct
                if hasattr(candidate, 'tm_year'):
                    return datetime(*candidate[:6])
                
                # Handle date string
                if isinstance(candidate, str):
                    return date_parser.parse(candidate)
            except Exception as e:
                logger.debug(f"Date parsing failed for {candidate}: {e}")
                continue
        
        return None
    
    def _extract_content(self, entry: Dict[str, Any]) -> str:
        """
        Extract article content/summary from RSS entry
        
        Args:
            entry: RSS feed entry
            
        Returns:
            Article content text
        """
        # Try various content fields
        content = (
            entry.get('content', [{}])[0].get('value', '') or
            entry.get('summary', '') or
            entry.get('description', '') or
            entry.get('summary_detail', {}).get('value', '')
        )
        
        # Clean HTML tags if present
        if content and '<' in content:
            from bs4 import BeautifulSoup
            content = BeautifulSoup(content, 'html.parser').get_text(separator=' ', strip=True)
        
        return content.strip()
    
    def parse_feed(self, feed_config: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Parse a single RSS feed and extract articles
        
        Args:
            feed_config: Feed configuration dictionary
            
        Returns:
            List of article dictionaries
        """
        feed_url = feed_config.get('url')
        feed_name = feed_config.get('name', feed_url)
        language = feed_config.get('language', 'en')
        region = feed_config.get('region', 'India')
        script = feed_config.get('script', '')
        
        logger.info(f"Parsing RSS feed: {feed_name} ({language})")
        
        try:
            # Parse the feed
            parsed = feedparser.parse(feed_url)
            
            if parsed.bozo:
                logger.warning(f"Feed parsing had issues: {feed_name} - {parsed.get('bozo_exception')}")
            
            if not parsed.entries:
                logger.warning(f"No entries found in feed: {feed_name}")
                return []
            
            articles = []
            
            for entry in parsed.entries:
                try:
                    # Extract basic fields
                    url = entry.get('link') or entry.get('id')
                    title = entry.get('title', '').strip()
                    
                    if not url or not title:
                        logger.debug(f"Skipping entry without URL or title in {feed_name}")
                        continue
                    
                    # Extract content
                    content = self._extract_content(entry)
                    summary = content[:500] if len(content) > 500 else content
                    
                    # Parse date
                    published_at = self._parse_date(entry)
                    
                    # Extract author
                    author = entry.get('author', '') or entry.get('dc:creator', '')
                    
                    # Extract categories/tags
                    categories = []
                    if 'tags' in entry:
                        categories = [tag.get('term', '') for tag in entry.get('tags', [])]
                    
                    # Build article dictionary
                    article = {
                        'url': url,
                        'title': title,
                        'content': content,
                        'summary': summary,
                        'source': feed_name,
                        'region': region,
                        'language': language,
                        'script': script,
                        'published_at': published_at,
                        'author': author,
                        'categories': categories,
                        'collected_at': datetime.utcnow(),
                        'collection_method': 'rss'
                    }
                    
                    articles.append(article)
                    
                except Exception as e:
                    logger.error(f"Error processing entry from {feed_name}: {e}")
                    continue
            
            logger.info(f"Extracted {len(articles)} articles from {feed_name}")
            return articles
            
        except Exception as e:
            logger.error(f"Failed to parse RSS feed {feed_name}: {e}")
            return []
    
    def collect_all_feeds(self, feed_filter: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """
        Collect articles from all configured RSS feeds
        
        Args:
            feed_filter: Optional filter dict with 'language', 'region', etc.
            
        Returns:
            List of all collected articles
        """
        if not self.feeds:
            logger.warning("No feeds configured")
            return []
        
        # Filter feeds if criteria provided
        feeds_to_collect = self.feeds
        if feed_filter:
            feeds_to_collect = [
                feed for feed in self.feeds
                if all(
                    feed.get(key) == value 
                    for key, value in feed_filter.items()
                )
            ]
        
        logger.info(f"Collecting from {len(feeds_to_collect)} RSS feeds")
        
        all_articles = []
        successful_feeds = 0
        failed_feeds = 0
        
        for feed_config in feeds_to_collect:
            try:
                articles = self.parse_feed(feed_config)
                all_articles.extend(articles)
                successful_feeds += 1
            except Exception as e:
                logger.error(f"Feed collection failed for {feed_config.get('name')}: {e}")
                failed_feeds += 1
        
        logger.info(
            f"RSS collection complete: {len(all_articles)} articles from "
            f"{successful_feeds} feeds ({failed_feeds} failed)"
        )
        
        return all_articles
    
    def collect_by_language(self, language: str) -> List[Dict[str, Any]]:
        """
        Collect articles from feeds of a specific language
        
        Args:
            language: Language code (en, hi, kn, ta, etc.)
            
        Returns:
            List of articles in the specified language
        """
        return self.collect_all_feeds({'language': language})
    
    def collect_by_region(self, region: str) -> List[Dict[str, Any]]:
        """
        Collect articles from feeds of a specific region
        
        Args:
            region: Region name (Karnataka, Tamil Nadu, etc.)
            
        Returns:
            List of articles from the specified region
        """
        return self.collect_all_feeds({'region': region})
    
    def get_feed_stats(self) -> Dict[str, Any]:
        """
        Get statistics about configured feeds
        
        Returns:
            Dictionary with feed statistics
        """
        if not self.feeds:
            return {'total_feeds': 0}
        
        languages = {}
        regions = {}
        
        for feed in self.feeds:
            lang = feed.get('language', 'unknown')
            region = feed.get('region', 'unknown')
            
            languages[lang] = languages.get(lang, 0) + 1
            regions[region] = regions.get(region, 0) + 1
        
        return {
            'total_feeds': len(self.feeds),
            'languages': languages,
            'regions': regions,
            'feeds_list': [
                {
                    'name': f.get('name'),
                    'language': f.get('language'),
                    'region': f.get('region'),
                    'url': f.get('url')
                }
                for f in self.feeds
            ]
        }


if __name__ == '__main__':
    # Test the RSS collector
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Test with a sample feed
    collector = RSSCollector()
    
    test_feed = {
        'name': 'Test Feed',
        'url': 'https://www.thehindu.com/news/national/feeder/default.rss',
        'language': 'en',
        'region': 'India',
        'script': 'Latin'
    }
    
    articles = collector.parse_feed(test_feed)
    print(f"\nCollected {len(articles)} articles")
    
    if articles:
        print(f"\nSample article:")
        print(f"Title: {articles[0]['title']}")
        print(f"Source: {articles[0]['source']}")
        print(f"Language: {articles[0]['language']}")
