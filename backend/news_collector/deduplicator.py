"""
Deduplication Module
Filters duplicate articles using multiple strategies:
- URL-based matching
- Hash-based content matching
- Semantic similarity for near-duplicates
"""

import logging
import hashlib
import re
from typing import List, Dict, Any, Set, Tuple
from datetime import datetime

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from fuzzywuzzy import fuzz

logger = logging.getLogger(__name__)


class Deduplicator:
    """
    Advanced deduplication system for news articles
    Handles exact duplicates and near-duplicates across languages
    """
    
    def __init__(
        self,
        similarity_threshold: float = 0.85,
        title_similarity_threshold: float = 0.90,
        use_semantic_dedup: bool = True
    ):
        """
        Initialize deduplicator
        
        Args:
            similarity_threshold: Content similarity threshold (0-1)
            title_similarity_threshold: Title similarity threshold (0-1)
            use_semantic_dedup: Enable TF-IDF based semantic deduplication
        """
        self.similarity_threshold = similarity_threshold
        self.title_similarity_threshold = title_similarity_threshold
        self.use_semantic_dedup = use_semantic_dedup
        
        # Track seen URLs and hashes
        self.seen_urls: Set[str] = set()
        self.seen_hashes: Set[str] = set()
        
        # For semantic deduplication
        self.vectorizer = TfidfVectorizer(
            max_features=5000,
            stop_words=None,  # Support multilingual
            ngram_range=(1, 2)
        ) if use_semantic_dedup else None
    
    def compute_content_hash(self, text: str) -> str:
        """
        Compute SHA-256 hash of normalized text
        
        Args:
            text: Text to hash
            
        Returns:
            Hexadecimal hash string
        """
        # Normalize text: lowercase, remove extra whitespace
        normalized = re.sub(r'\s+', ' ', text.lower().strip())
        return hashlib.sha256(normalized.encode('utf-8')).hexdigest()
    
    def compute_article_hash(self, article: Dict[str, Any]) -> str:
        """
        Compute unique hash for an article based on title + content
        
        Args:
            article: Article dictionary
            
        Returns:
            Hash string
        """
        title = article.get('title', '')
        content = article.get('content', '') or article.get('summary', '')
        combined = f"{title}\n{content}"
        return self.compute_content_hash(combined)
    
    def normalize_url(self, url: str) -> str:
        """
        Normalize URL for comparison (remove tracking params, etc.)
        
        Args:
            url: Original URL
            
        Returns:
            Normalized URL
        """
        # Remove common tracking parameters
        url = re.sub(r'[?&](utm_|fbclid|gclid|ref=)[^&]*', '', url)
        
        # Remove trailing slashes
        url = url.rstrip('/')
        
        # Remove URL fragments
        url = re.sub(r'#.*$', '', url)
        
        return url.lower()
    
    def is_duplicate_by_url(self, article: Dict[str, Any]) -> bool:
        """
        Check if article is duplicate based on URL
        
        Args:
            article: Article dictionary
            
        Returns:
            True if duplicate URL found
        """
        url = article.get('url', '')
        if not url:
            return False
        
        normalized_url = self.normalize_url(url)
        
        if normalized_url in self.seen_urls:
            logger.debug(f"Duplicate URL detected: {url}")
            return True
        
        return False
    
    def is_duplicate_by_hash(self, article: Dict[str, Any]) -> bool:
        """
        Check if article is duplicate based on content hash
        
        Args:
            article: Article dictionary
            
        Returns:
            True if duplicate content found
        """
        content_hash = self.compute_article_hash(article)
        
        if content_hash in self.seen_hashes:
            logger.debug(f"Duplicate content hash: {article.get('title', '')[:50]}")
            return True
        
        return False
    
    def title_similarity(self, title1: str, title2: str) -> float:
        """
        Calculate similarity between two titles using fuzzy matching
        
        Args:
            title1: First title
            title2: Second title
            
        Returns:
            Similarity score (0-1)
        """
        if not title1 or not title2:
            return 0.0
        
        # Use token sort ratio for better matching
        score = fuzz.token_sort_ratio(title1.lower(), title2.lower())
        return score / 100.0
    
    def content_similarity(self, content1: str, content2: str) -> float:
        """
        Calculate semantic similarity between two content texts
        Uses TF-IDF vectorization and cosine similarity
        
        Args:
            content1: First content
            content2: Second content
            
        Returns:
            Similarity score (0-1)
        """
        if not content1 or not content2:
            return 0.0
        
        if not self.vectorizer:
            return 0.0
        
        try:
            # Vectorize both texts
            tfidf_matrix = self.vectorizer.fit_transform([content1, content2])
            
            # Calculate cosine similarity
            similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
            return float(similarity)
        except Exception as e:
            logger.debug(f"Content similarity calculation failed: {e}")
            return 0.0
    
    def is_near_duplicate(
        self, 
        article: Dict[str, Any],
        existing_articles: List[Dict[str, Any]]
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Check if article is near-duplicate of existing articles
        Uses title similarity and content similarity
        
        Args:
            article: New article to check
            existing_articles: List of already processed articles
            
        Returns:
            Tuple of (is_duplicate, matching_article)
        """
        if not existing_articles:
            return False, None
        
        new_title = article.get('title', '')
        new_content = article.get('content', '') or article.get('summary', '')
        
        for existing in existing_articles:
            existing_title = existing.get('title', '')
            existing_content = existing.get('content', '') or existing.get('summary', '')
            
            # Check title similarity
            title_sim = self.title_similarity(new_title, existing_title)
            
            if title_sim >= self.title_similarity_threshold:
                logger.debug(
                    f"Near-duplicate by title similarity: {title_sim:.2f} "
                    f"between '{new_title[:40]}' and '{existing_title[:40]}'"
                )
                return True, existing
            
            # Check content similarity (more expensive, only if titles are somewhat similar)
            if self.use_semantic_dedup and title_sim > 0.5:
                content_sim = self.content_similarity(new_content, existing_content)
                
                if content_sim >= self.similarity_threshold:
                    logger.debug(
                        f"Near-duplicate by content similarity: {content_sim:.2f}"
                    )
                    return True, existing
        
        return False, None
    
    def mark_as_seen(self, article: Dict[str, Any]):
        """
        Mark article as seen (add to tracking sets)
        
        Args:
            article: Article to mark
        """
        # Add URL
        url = article.get('url', '')
        if url:
            self.seen_urls.add(self.normalize_url(url))
        
        # Add content hash
        content_hash = self.compute_article_hash(article)
        self.seen_hashes.add(content_hash)
    
    def filter_duplicates(
        self, 
        articles: List[Dict[str, Any]],
        check_near_duplicates: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Filter out duplicate articles from a list
        
        Args:
            articles: List of articles to filter
            check_near_duplicates: Also check for near-duplicates (slower)
            
        Returns:
            List of unique articles
        """
        unique_articles = []
        duplicate_count = 0
        
        for article in articles:
            # Check exact duplicates
            if self.is_duplicate_by_url(article):
                duplicate_count += 1
                continue
            
            if self.is_duplicate_by_hash(article):
                duplicate_count += 1
                continue
            
            # Check near duplicates
            if check_near_duplicates:
                is_near_dup, _ = self.is_near_duplicate(article, unique_articles)
                if is_near_dup:
                    duplicate_count += 1
                    continue
            
            # Not a duplicate - add to unique list
            unique_articles.append(article)
            self.mark_as_seen(article)
        
        logger.info(
            f"Deduplication: {len(unique_articles)} unique articles "
            f"({duplicate_count} duplicates removed from {len(articles)} total)"
        )
        
        return unique_articles
    
    def reset(self):
        """Reset seen URLs and hashes"""
        self.seen_urls.clear()
        self.seen_hashes.clear()
        logger.info("Deduplicator cache reset")
    
    def get_stats(self) -> Dict[str, int]:
        """
        Get deduplication statistics
        
        Returns:
            Dictionary with stats
        """
        return {
            'seen_urls': len(self.seen_urls),
            'seen_hashes': len(self.seen_hashes)
        }


def remove_duplicates_from_database(
    articles: List[Dict[str, Any]],
    db_hashes: Set[str]
) -> List[Dict[str, Any]]:
    """
    Filter articles that already exist in database
    
    Args:
        articles: New articles to check
        db_hashes: Set of content hashes from database
        
    Returns:
        List of truly new articles
    """
    dedup = Deduplicator()
    new_articles = []
    
    for article in articles:
        article_hash = dedup.compute_article_hash(article)
        
        if article_hash not in db_hashes:
            new_articles.append(article)
        else:
            logger.debug(f"Article already in database: {article.get('title', '')[:50]}")
    
    logger.info(
        f"Database deduplication: {len(new_articles)} new articles "
        f"({len(articles) - len(new_articles)} already in database)"
    )
    
    return new_articles


if __name__ == '__main__':
    # Test deduplicator
    logging.basicConfig(level=logging.INFO)
    
    dedup = Deduplicator()
    
    # Test articles
    articles = [
        {
            'url': 'https://example.com/article1',
            'title': 'Government announces new policy',
            'content': 'The government has announced a new policy for education...'
        },
        {
            'url': 'https://example.com/article1?utm_source=twitter',
            'title': 'Government announces new policy',
            'content': 'The government has announced a new policy for education...'
        },
        {
            'url': 'https://example.com/article2',
            'title': 'Government announces new education policy',
            'content': 'The government announced a new education policy today...'
        },
        {
            'url': 'https://example.com/article3',
            'title': 'Completely different article',
            'content': 'This is about something entirely different...'
        }
    ]
    
    unique = dedup.filter_duplicates(articles)
    print(f"\nOriginal: {len(articles)} articles")
    print(f"Unique: {len(unique)} articles")
    print(f"Stats: {dedup.get_stats()}")
