"""
Web Scraper Module for Non-RSS News Sources
Uses BeautifulSoup, Newspaper3k, and custom scraping logic
Supports 11+ Indian languages
"""

import logging
import time
import hashlib
from datetime import datetime
from typing import Dict, List, Optional, Any
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from newspaper import Article as NewspaperArticle
from fake_useragent import UserAgent

logger = logging.getLogger(__name__)


class WebScraper:
    """
    Advanced web scraper for news articles from regional Indian sources
    Supports multiple scraping strategies and handles various page structures
    """
    
    def __init__(self, timeout: int = 30, retry_count: int = 3):
        """
        Initialize web scraper
        
        Args:
            timeout: Request timeout in seconds
            retry_count: Number of retries for failed requests
        """
        self.timeout = timeout
        self.retry_count = retry_count
        self.ua = UserAgent()
        self.session = requests.Session()
        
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
        """
        Fetch HTML content from URL with retry logic
        
        Args:
            url: URL to fetch
            
        Returns:
            HTML content or None if failed
        """
        for attempt in range(self.retry_count):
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
                
            except requests.exceptions.RequestException as e:
                logger.warning(f"Attempt {attempt + 1} failed for {url}: {e}")
                if attempt < self.retry_count - 1:
                    time.sleep(2 ** attempt)  # Exponential backoff
                else:
                    logger.error(f"Failed to fetch {url} after {self.retry_count} attempts")
                    return None
    
    def scrape_with_newspaper3k(self, url: str, language: str = 'en') -> Optional[Dict[str, Any]]:
        """
        Scrape article using Newspaper3k library (best for standard news sites)
        
        Args:
            url: Article URL
            language: Language code (en, hi, ta, etc.)
            
        Returns:
            Article dictionary with title, content, date, etc.
        """
        try:
            article = NewspaperArticle(url, language=language)
            article.download()
            article.parse()
            
            # Try to extract publish date
            try:
                article.nlp()
            except:
                pass  # NLP features are optional
            
            if not article.title or not article.text:
                logger.warning(f"Newspaper3k: Incomplete article from {url}")
                return None
            
            return {
                'url': url,
                'title': article.title.strip(),
                'content': article.text.strip(),
                'summary': article.summary if hasattr(article, 'summary') else '',
                'published_at': article.publish_date,
                'authors': article.authors,
                'images': list(article.images),
                'top_image': article.top_image,
                'keywords': article.keywords if hasattr(article, 'keywords') else [],
                'scraping_method': 'newspaper3k'
            }
            
        except Exception as e:
            logger.error(f"Newspaper3k scraping failed for {url}: {e}")
            return None
    
    def scrape_with_beautifulsoup(
        self, 
        url: str, 
        title_selectors: List[str] = None,
        content_selectors: List[str] = None,
        date_selectors: List[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Scrape article using BeautifulSoup with custom selectors
        More flexible for sites with non-standard layouts
        
        Args:
            url: Article URL
            title_selectors: CSS selectors for title (priority order)
            content_selectors: CSS selectors for content
            date_selectors: CSS selectors for date
            
        Returns:
            Article dictionary
        """
        # Default selectors for common news site patterns
        if not title_selectors:
            title_selectors = [
                'h1.article-title', 'h1.entry-title', 'h1.post-title',
                'h1[itemprop="headline"]', 'article h1', 'h1.title',
                '.article-heading h1', 'h1'
            ]
        
        if not content_selectors:
            content_selectors = [
                'div.article-content', 'div.entry-content', 'div.post-content',
                'article div.content', 'div[itemprop="articleBody"]',
                '.story-content', '.article-body', 'article p'
            ]
        
        if not date_selectors:
            date_selectors = [
                'time[datetime]', 'span.published-date', 'div.article-date',
                'meta[property="article:published_time"]', '.post-date',
                'span.entry-date', 'time.updated'
            ]
        
        try:
            html = self._fetch_page(url)
            if not html:
                return None
            
            soup = BeautifulSoup(html, 'lxml')
            
            # Extract title
            title = None
            for selector in title_selectors:
                element = soup.select_one(selector)
                if element:
                    title = element.get_text(strip=True)
                    if title:
                        break
            
            if not title:
                logger.warning(f"BeautifulSoup: No title found for {url}")
                return None
            
            # Extract content
            content_parts = []
            for selector in content_selectors:
                elements = soup.select(selector)
                if elements:
                    for elem in elements:
                        text = elem.get_text(strip=True)
                        if len(text) > 50:  # Avoid short snippets
                            content_parts.append(text)
                    if content_parts:
                        break
            
            content = '\n\n'.join(content_parts)
            
            if not content or len(content) < 100:
                logger.warning(f"BeautifulSoup: Insufficient content from {url}")
                return None
            
            # Extract date
            published_at = None
            for selector in date_selectors:
                element = soup.select_one(selector)
                if element:
                    date_str = element.get('datetime') or element.get_text(strip=True)
                    if date_str:
                        try:
                            from dateutil import parser as date_parser
                            published_at = date_parser.parse(date_str)
                            break
                        except:
                            pass
            
            # Extract summary (first paragraph or meta description)
            summary = ''
            meta_desc = soup.find('meta', {'name': 'description'})
            if meta_desc and meta_desc.get('content'):
                summary = meta_desc.get('content').strip()
            elif content_parts:
                summary = content_parts[0][:500] if len(content_parts[0]) > 500 else content_parts[0]
            
            # Extract images
            images = []
            for img in soup.find_all('img', {'src': True}):
                img_url = urljoin(url, img['src'])
                if img_url not in images and not img_url.endswith(('.svg', '.gif')):
                    images.append(img_url)
            
            return {
                'url': url,
                'title': title,
                'content': content,
                'summary': summary,
                'published_at': published_at,
                'images': images[:5],  # Top 5 images
                'top_image': images[0] if images else None,
                'scraping_method': 'beautifulsoup'
            }
            
        except Exception as e:
            logger.error(f"BeautifulSoup scraping failed for {url}: {e}")
            return None
    
    def scrape_article(
        self, 
        url: str, 
        language: str = 'en',
        custom_selectors: Dict[str, List[str]] = None,
        prefer_newspaper: bool = True
    ) -> Optional[Dict[str, Any]]:
        """
        Smart article scraping with fallback
        Tries Newspaper3k first, falls back to BeautifulSoup
        
        Args:
            url: Article URL
            language: Language code
            custom_selectors: Custom CSS selectors for BeautifulSoup
            prefer_newspaper: Try Newspaper3k first
            
        Returns:
            Scraped article data
        """
        logger.info(f"Scraping article: {url}")
        
        result = None
        
        # Try Newspaper3k first (faster and cleaner for standard sites)
        if prefer_newspaper:
            result = self.scrape_with_newspaper3k(url, language)
        
        # Fallback to BeautifulSoup if Newspaper3k failed
        if not result:
            logger.debug(f"Falling back to BeautifulSoup for {url}")
            selectors = custom_selectors or {}
            result = self.scrape_with_beautifulsoup(
                url,
                title_selectors=selectors.get('title'),
                content_selectors=selectors.get('content'),
                date_selectors=selectors.get('date')
            )
        
        # Try opposite method if both failed
        if not result and prefer_newspaper:
            logger.debug(f"Final fallback to BeautifulSoup for {url}")
            selectors = custom_selectors or {}
            result = self.scrape_with_beautifulsoup(
                url,
                title_selectors=selectors.get('title'),
                content_selectors=selectors.get('content'),
                date_selectors=selectors.get('date')
            )
        
        if result:
            result['scraped_at'] = datetime.utcnow()
            logger.info(f"Successfully scraped: {result['title'][:50]}...")
        else:
            logger.error(f"All scraping methods failed for {url}")
        
        return result
    
    def scrape_news_list(
        self, 
        source_url: str,
        article_link_selectors: List[str] = None,
        max_articles: int = 20
    ) -> List[str]:
        """
        Scrape list of article URLs from a news source homepage
        
        Args:
            source_url: Homepage or category page URL
            article_link_selectors: CSS selectors for article links
            max_articles: Maximum articles to extract
            
        Returns:
            List of article URLs
        """
        if not article_link_selectors:
            article_link_selectors = [
                'article a', '.article-link', '.news-item a',
                '.story-card a', 'h3 a', 'h2 a', '.headline a'
            ]
        
        try:
            html = self._fetch_page(source_url)
            if not html:
                return []
            
            soup = BeautifulSoup(html, 'lxml')
            article_urls = set()
            base_domain = urlparse(source_url).netloc
            
            for selector in article_link_selectors:
                links = soup.select(selector)
                for link in links:
                    href = link.get('href')
                    if href:
                        # Resolve relative URLs
                        full_url = urljoin(source_url, href)
                        
                        # Filter out non-article links
                        if (urlparse(full_url).netloc == base_domain and
                            not any(x in full_url.lower() for x in [
                                'login', 'register', 'about', 'contact', 
                                'category', 'tag', 'author', '#', 'javascript:'
                            ])):
                            article_urls.add(full_url)
                            
                            if len(article_urls) >= max_articles:
                                break
                
                if len(article_urls) >= max_articles:
                    break
            
            logger.info(f"Found {len(article_urls)} article URLs from {source_url}")
            return list(article_urls)[:max_articles]
            
        except Exception as e:
            logger.error(f"Failed to scrape news list from {source_url}: {e}")
            return []
    
    def scrape_source(
        self,
        source_config: Dict[str, Any],
        max_articles: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Scrape multiple articles from a news source
        
        Args:
            source_config: Source configuration with URL, language, selectors
            max_articles: Maximum articles to scrape
            
        Returns:
            List of scraped articles
        """
        source_url = source_config.get('url')
        language = source_config.get('language', 'en')
        name = source_config.get('name', source_url)
        region = source_config.get('region', 'India')
        
        logger.info(f"Scraping source: {name} ({language})")
        
        # Get article URLs
        article_urls = self.scrape_news_list(
            source_url,
            article_link_selectors=source_config.get('article_selectors'),
            max_articles=max_articles
        )
        
        if not article_urls:
            logger.warning(f"No article URLs found for {name}")
            return []
        
        # Scrape each article
        articles = []
        for url in article_urls:
            try:
                article_data = self.scrape_article(
                    url,
                    language=language,
                    custom_selectors=source_config.get('selectors'),
                    prefer_newspaper=source_config.get('prefer_newspaper', True)
                )
                
                if article_data:
                    # Add source metadata
                    article_data['source'] = name
                    article_data['region'] = region
                    article_data['language'] = language
                    article_data['script'] = source_config.get('script', '')
                    articles.append(article_data)
                    
                time.sleep(1)  # Be polite, avoid hammering servers
                
            except Exception as e:
                logger.error(f"Error scraping article {url}: {e}")
                continue
        
        logger.info(f"Successfully scraped {len(articles)} articles from {name}")
        return articles


if __name__ == '__main__':
    # Test the scraper
    logging.basicConfig(level=logging.INFO)
    
    scraper = WebScraper()
    
    # Test with a sample URL
    test_url = "https://www.thehindu.com/news/national/"
    urls = scraper.scrape_news_list(test_url, max_articles=5)
    print(f"Found {len(urls)} articles")
    
    if urls:
        article = scraper.scrape_article(urls[0])
        if article:
            print(f"\nTitle: {article['title']}")
            print(f"Content length: {len(article['content'])} chars")
