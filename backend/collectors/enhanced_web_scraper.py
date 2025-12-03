"""
Enhanced Web Scraper Collector with Article Link Discovery
Integrates scraping_sources.yaml into the news collection system
Uses newspaper3k (primary) and BeautifulSoup (fallback)
"""
import sys
import os
import logging
import time
from datetime import datetime
from typing import Dict, Any, List, Optional
from urllib.parse import urljoin, urlparse

import yaml
import requests
from bs4 import BeautifulSoup
from newspaper import Article as NewspaperArticle
from fake_useragent import UserAgent

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import get_database, Article
from app.nlp_model import NLPModel
from app.language_processor import MultilingualProcessor
from app.utils import compute_article_hash, normalize_sentiment
from app.goi_filter import stage2_keyword_filter, classify_goi_relevance

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class EnhancedWebScraper:
    """
    Enhanced Web Scraper that:
    1. Discovers article links from listing pages
    2. Scrapes each article independently
    3. Uses newspaper3k (primary) + BeautifulSoup (fallback)
    4. Saves to database with source_type='scraper'
    5. Logs failed URLs
    """
    
    def __init__(self, db, sources_file: str = "app/scraping_sources.yaml", 
                 timeout: int = 30, max_articles_per_source: int = 20):
        """
        Initialize Enhanced Web Scraper
        
        Args:
            db: Database instance
            sources_file: Path to web scraping sources configuration
            timeout: Request timeout in seconds
            max_articles_per_source: Max articles to scrape per source
        """
        self.db = db
        self.nlp = NLPModel()
        self.lang_processor = MultilingualProcessor()
        self.sources = self._load_sources(sources_file)
        self.timeout = timeout
        self.max_articles_per_source = max_articles_per_source
        self.ua = UserAgent()
        self.session = requests.Session()
        
        # Track failed URLs
        self.failed_urls = []
        
        logger.info(f"Enhanced Web Scraper initialized with {len(self.sources)} sources")
    
    def _load_sources(self, path: str) -> List[Dict[str, Any]]:
        """Load web scraping sources from YAML configuration"""
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                sources = data.get("sources", [])
                logger.info(f"Loaded {len(sources)} web scraping sources from {path}")
                return sources
        except FileNotFoundError:
            logger.error(f"Sources file not found: {path}")
            return []
        except Exception as e:
            logger.error(f"Error loading sources: {e}")
            return []
    
    def _get_headers(self) -> Dict[str, str]:
        """Generate random user agent headers to avoid blocking"""
        return {
            'User-Agent': self.ua.random,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        }
    
    def _fetch_page(self, url: str) -> Optional[str]:
        """Fetch HTML content from URL with retry logic"""
        try:
            response = self.session.get(
                url,
                headers=self._get_headers(),
                timeout=self.timeout,
                allow_redirects=True
            )
            response.raise_for_status()
            response.encoding = response.apparent_encoding
            return response.text
        except Exception as e:
            logger.error(f"Failed to fetch {url}: {e}")
            self.failed_urls.append({
                'url': url,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            })
            return None
    
    def _discover_article_links(self, base_url: str, html: str, max_links: int = 20) -> List[str]:
        """
        Discover article links from a listing/category page
        
        Args:
            base_url: Base URL for resolving relative links
            html: HTML content of the page
            max_links: Maximum number of links to extract
            
        Returns:
            List of absolute article URLs
        """
        try:
            soup = BeautifulSoup(html, 'lxml')
            links = []
            
            # Common selectors for article links
            selectors = [
                'article a[href]',
                'div.story a[href]',
                'div.article a[href]',
                'div.news-item a[href]',
                'h2 a[href]',
                'h3 a[href]',
                '.headline a[href]',
                '.title a[href]',
            ]
            
            for selector in selectors:
                for link in soup.select(selector):
                    href = link.get('href')
                    if href and not href.startswith('#') and not href.startswith('javascript:'):
                        absolute_url = urljoin(base_url, href)
                        
                        # Filter out non-article URLs
                        if self._is_article_url(absolute_url):
                            links.append(absolute_url)
                            if len(links) >= max_links:
                                break
                
                if len(links) >= max_links:
                    break
            
            # Remove duplicates while preserving order
            seen = set()
            unique_links = []
            for link in links:
                if link not in seen:
                    seen.add(link)
                    unique_links.append(link)
            
            logger.info(f"Discovered {len(unique_links)} article links from {base_url}")
            return unique_links[:max_links]
            
        except Exception as e:
            logger.error(f"Failed to discover links from {base_url}: {e}")
            return []
    
    def _is_article_url(self, url: str) -> bool:
        """Check if URL looks like an article (not homepage, category, tag, etc.)"""
        parsed = urlparse(url)
        path = parsed.path.lower()
        
        # Exclude common non-article patterns
        exclude_patterns = [
            '/tag/', '/tags/', '/category/', '/categories/',
            '/author/', '/authors/', '/archive/', '/search/',
            '/page/', '/feed/', '/rss', '.xml', '.pdf',
            '/images/', '/videos/', '/photos/',
        ]
        
        for pattern in exclude_patterns:
            if pattern in path:
                return False
        
        # Include if path has reasonable depth (likely an article)
        return path.count('/') >= 2 or len(path) > 10
    
    def _scrape_with_newspaper3k(self, url: str, language: str = 'en') -> Optional[Dict[str, Any]]:
        """
        Scrape article using Newspaper3k (PRIMARY METHOD)
        
        Args:
            url: Article URL
            language: Language code
            
        Returns:
            Article data dictionary or None
        """
        try:
            article = NewspaperArticle(url, language=language)
            article.download()
            article.parse()
            
            # Try NLP for keywords and summary
            try:
                article.nlp()
            except:
                pass
            
            if not article.title or not article.text:
                logger.warning(f"Newspaper3k: Incomplete extraction from {url}")
                return None
            
            logger.info(f"✅ Newspaper3k: {article.title[:60]}")
            
            return {
                'title': article.title,
                'content': article.text,
                'summary': article.summary if hasattr(article, 'summary') and article.summary else article.text[:500],
                'url': url,
                'published_at': article.publish_date,
                'authors': article.authors,
                'scraping_method': 'newspaper3k'
            }
            
        except Exception as e:
            logger.warning(f"Newspaper3k failed for {url}: {e}")
            return None
    
    def _scrape_with_beautifulsoup(self, url: str, html: str) -> Optional[Dict[str, Any]]:
        """
        Scrape article using BeautifulSoup (FALLBACK METHOD)
        
        Args:
            url: Article URL
            html: HTML content
            
        Returns:
            Article data dictionary or None
        """
        try:
            soup = BeautifulSoup(html, 'lxml')
            
            # Extract title
            title = None
            title_selectors = ['h1', 'h1.title', 'h1.headline', '.article-title', '.story-title']
            for selector in title_selectors:
                tag = soup.select_one(selector)
                if tag and tag.get_text(strip=True):
                    title = tag.get_text(strip=True)
                    break
            
            if not title:
                logger.warning(f"BeautifulSoup: No title found for {url}")
                return None
            
            # Extract content
            content_paragraphs = []
            content_selectors = [
                'article p',
                'div.article-body p',
                'div.story-content p',
                'div.content p',
                '.article-content p'
            ]
            
            for selector in content_selectors:
                paragraphs = soup.select(selector)
                if paragraphs and len(paragraphs) >= 3:
                    content_paragraphs = [p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True)]
                    break
            
            if not content_paragraphs or len(content_paragraphs) < 3:
                logger.warning(f"BeautifulSoup: Insufficient content from {url}")
                return None
            
            content = '\n\n'.join(content_paragraphs)
            
            logger.info(f"✅ BeautifulSoup: {title[:60]}")
            
            return {
                'title': title,
                'content': content,
                'summary': content[:500],
                'url': url,
                'published_at': None,
                'authors': [],
                'scraping_method': 'beautifulsoup'
            }
            
        except Exception as e:
            logger.error(f"BeautifulSoup scraping failed for {url}: {e}")
            return None
    
    def _scrape_article(self, url: str, source_meta: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Scrape a single article (tries newspaper3k first, then BeautifulSoup)
        
        Args:
            url: Article URL
            source_meta: Source metadata (language, region, etc.)
            
        Returns:
            Scraped article data or None
        """
        language = source_meta.get('language', 'en')
        
        # Try Newspaper3k first (PRIMARY)
        if source_meta.get('prefer_newspaper', True):
            result = self._scrape_with_newspaper3k(url, language)
            if result:
                return result
            logger.info(f"Falling back to BeautifulSoup for {url}")
        
        # Fallback to BeautifulSoup
        html = self._fetch_page(url)
        if html:
            return self._scrape_with_beautifulsoup(url, html)
        
        logger.error(f"❌ Failed to scrape {url}")
        self.failed_urls.append({
            'url': url,
            'error': 'Both newspaper3k and BeautifulSoup failed',
            'timestamp': datetime.now().isoformat()
        })
        return None
    
    def _article_to_db_format(self, scraped_data: Dict[str, Any], source_meta: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert scraped article to database format with full NLP processing
        
        Args:
            scraped_data: Raw scraped data
            source_meta: Source metadata
            
        Returns:
            Article dictionary ready for database insertion
        """
        url = scraped_data.get('url')
        title = scraped_data.get('title', '')
        content = scraped_data.get('content', '')
        summary = scraped_data.get('summary', content[:500])
        source = source_meta.get('name')
        region = source_meta.get('region')
        language = source_meta.get('language')
        script = source_meta.get('script')
        published_at = scraped_data.get('published_at')

        # Auto-detect language and script from content
        detected_lang = None
        detected_script = None
        lang_confidence = None
        full_text = f"{title}\n\n{content}"
        
        if full_text.strip():
            lang_result = self.lang_processor.detect_language(full_text)
            detected_lang = lang_result.get("code")
            detected_script = lang_result.get("script")
            lang_confidence = lang_result.get("confidence")
            
            if not language or (lang_confidence and lang_confidence > 0.85):
                language = detected_lang or language
        
        # Translate non-English content
        text_for_nlp = full_text
        translated_title = None
        translated_summary = None
        
        if language and language != "en":
            logger.debug(f"Translating {language} content to English for NLP")
            translated_text = self.lang_processor.translate_to_english(full_text, language)
            if translated_text:
                text_for_nlp = translated_text
                translated_title = self.lang_processor.translate_to_english(title, language)
                translated_summary = self.lang_processor.translate_to_english(summary, language)

        # Stage 2: GoI keyword pre-filter
        prelim_goi = stage2_keyword_filter(full_text, detected_lang or language)

        # NLP analysis
        sentiment_label = None
        sentiment_score = None
        sentiment_polarity = None
        topic_labels = None
        entities = None
        is_goi = False
        relevance_score = 0.0
        goi_ministries = []
        goi_schemes = []
        goi_entities = []
        goi_matched_terms = []

        if self.nlp and text_for_nlp.strip():
            try:
                nlp_result = self.nlp.analyze_text(text_for_nlp)
                
                sentiment_label = nlp_result.get("sentiment", {}).get("label")
                sentiment_score = nlp_result.get("sentiment", {}).get("score")
                sentiment_polarity = nlp_result.get("sentiment", {}).get("polarity")
                sentiment_label = normalize_sentiment(sentiment_label)
                
                topic_labels = nlp_result.get("topics", [])
                entities = nlp_result.get("entities", [])
                
                if prelim_goi:
                    goi_data = classify_goi_relevance(text_for_nlp)
                    is_goi = goi_data.get("is_goi", False)
                    relevance_score = goi_data.get("relevance_score", 0.0)
                    goi_ministries = goi_data.get("ministries", [])
                    goi_schemes = goi_data.get("schemes", [])
                    goi_entities = goi_data.get("entities", [])
                    goi_matched_terms = goi_data.get("matched_terms", [])
                
            except Exception as e:
                logger.error(f"NLP processing failed: {e}")

        article_hash = compute_article_hash(url, title)

        return {
            "url": url,
            "title": title,
            "summary": summary,
            "content": content,
            "source": source,
            "source_type": "scraper",  # ✅ Mark as web-scraped
            "region": region,
            "language": language,
            "detected_language": detected_lang,
            "detected_script": detected_script,
            "language_confidence": lang_confidence,
            "translated_title": translated_title,
            "translated_summary": translated_summary,
            "published_at": published_at,
            "sentiment_label": sentiment_label,
            "sentiment_score": sentiment_score,
            "sentiment_polarity": sentiment_polarity,
            "topic_labels": topic_labels,
            "entities": entities,
            "hash": article_hash,
            "is_goi": is_goi,
            "relevance_score": relevance_score,
            "goi_ministries": goi_ministries,
            "goi_schemes": goi_schemes,
            "goi_entities": goi_entities,
            "goi_matched_terms": goi_matched_terms,
        }
    
    def collect_from_source(self, source_meta: Dict[str, Any]) -> int:
        """
        Collect articles from a single web source
        
        Args:
            source_meta: Source metadata dictionary
            
        Returns:
            Number of new articles collected
        """
        source_url = source_meta.get("url")
        source_name = source_meta.get("name", "Unknown")
        
        if not source_url:
            logger.warning(f"No URL for source: {source_name}")
            return 0
        
        logger.info(f"🔍 Scraping from: {source_name} ({source_url})")
        
        try:
            # Fetch the listing page
            html = self._fetch_page(source_url)
            if not html:
                return 0
            
            # Discover article links
            article_urls = self._discover_article_links(source_url, html, self.max_articles_per_source)
            
            if not article_urls:
                logger.warning(f"No article links found on {source_name}")
                return 0
            
            logger.info(f"Found {len(article_urls)} articles on {source_name}")
            
            new_count = 0
            with self.db.get_session() as session:
                for article_url in article_urls:
                    try:
                        # Check if already exists (by URL)
                        existing = session.query(Article).filter_by(url=article_url).first()
                        if existing:
                            logger.debug(f"Skipping duplicate URL: {article_url}")
                            continue
                        
                        # Scrape the article
                        scraped_data = self._scrape_article(article_url, source_meta)
                        
                        if not scraped_data:
                            continue
                        
                        # Convert to DB format
                        article_data = self._article_to_db_format(scraped_data, source_meta)
                        
                        # Check hash for duplicates
                        existing_hash = session.query(Article).filter_by(hash=article_data["hash"]).first()
                        if existing_hash:
                            logger.debug(f"Skipping duplicate hash: {article_data['title'][:50]}")
                            continue
                        
                        # Save new article
                        article = Article(**article_data)
                        session.add(article)
                        new_count += 1
                        logger.info(f"💾 Saved: {article_data['title'][:70]} ({article_data['language']})")
                        
                        # Commit periodically to avoid large transactions
                        if new_count % 5 == 0:
                            session.commit()
                        
                        # Respectful delay between article scrapes
                        time.sleep(1)
                        
                    except Exception as e:
                        logger.error(f"Error processing article {article_url}: {e}")
                        continue
                
                session.commit()
            
            logger.info(f"✅ Collected {new_count} new articles from {source_name}")
            return new_count
            
        except Exception as e:
            logger.error(f"Failed to scrape from {source_name}: {e}")
            return 0
    
    def collect_all(self) -> Dict[str, Any]:
        """
        Collect from all configured web scraping sources
        
        Returns:
            Statistics dictionary
        """
        logger.info("=" * 70)
        logger.info("🕷️  Starting Enhanced Web Scraping Collection")
        logger.info("=" * 70)
        
        start_time = datetime.now()
        total_new = 0
        successful_sources = 0
        failed_sources = 0
        
        for source_meta in self.sources:
            try:
                new_count = self.collect_from_source(source_meta)
                total_new += new_count
                if new_count > 0:
                    successful_sources += 1
                else:
                    failed_sources += 1
                
                # Respectful delay between sources
                time.sleep(2)
                
            except Exception as e:
                logger.error(f"Failed to process source {source_meta.get('name')}: {e}")
                failed_sources += 1
        
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        stats = {
            "total_sources": len(self.sources),
            "successful_sources": successful_sources,
            "failed_sources": failed_sources,
            "total_new_articles": total_new,
            "duration_seconds": duration,
            "source_type": "scraper",
            "failed_urls_count": len(self.failed_urls)
        }
        
        logger.info("=" * 70)
        logger.info("✅ Web Scraping Collection Complete")
        logger.info(f"Total Sources: {stats['total_sources']}")
        logger.info(f"Successful: {stats['successful_sources']}")
        logger.info(f"Failed: {stats['failed_sources']}")
        logger.info(f"New Articles: {stats['total_new_articles']}")
        logger.info(f"Failed URLs: {stats['failed_urls_count']}")
        logger.info(f"Duration: {stats['duration_seconds']:.2f}s")
        logger.info("=" * 70)
        
        # Log failed URLs to file
        if self.failed_urls:
            self._log_failed_urls()
        
        return stats
    
    def _log_failed_urls(self):
        """Log failed URLs to a file for review"""
        try:
            log_file = f"scraping_failures_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
            with open(log_file, 'w', encoding='utf-8') as f:
                f.write(f"Scraping Failures - {datetime.now().isoformat()}\n")
                f.write("=" * 70 + "\n\n")
                for failure in self.failed_urls:
                    f.write(f"URL: {failure['url']}\n")
                    f.write(f"Error: {failure['error']}\n")
                    f.write(f"Timestamp: {failure['timestamp']}\n")
                    f.write("-" * 70 + "\n")
            
            logger.info(f"📝 Failed URLs logged to: {log_file}")
        except Exception as e:
            logger.error(f"Failed to write failure log: {e}")


def main():
    """Main entry point for enhanced web scraper"""
    logger.info("NewsScope India - Enhanced Web Scraper Collector")
    logger.info("Newspaper3k (primary) + BeautifulSoup (fallback)")
    
    # Initialize database
    db = get_database()
    
    # Create collector
    collector = EnhancedWebScraper(db)
    
    # Run collection
    stats = collector.collect_all()
    
    # Show database statistics
    with db.get_session() as session:
        total_articles = session.query(Article).count()
        scraper_articles = session.query(Article).filter_by(source_type='scraper').count()
        
        logger.info(f"\n📊 Database Statistics:")
        logger.info(f"Total articles: {total_articles}")
        logger.info(f"Scraper articles: {scraper_articles}")
        
        # Language distribution
        from sqlalchemy import func
        lang_stats = session.query(
            Article.language,
            func.count(Article.id)
        ).filter_by(source_type='scraper').group_by(Article.language).all()
        
        logger.info("\n🌍 Scraped Articles by Language:")
        for lang, count in sorted(lang_stats, key=lambda x: x[1], reverse=True):
            logger.info(f"  {lang or 'Unknown'}: {count}")


if __name__ == "__main__":
    main()
