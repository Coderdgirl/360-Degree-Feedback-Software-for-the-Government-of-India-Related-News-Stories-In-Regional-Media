"""
Independent RSS Feed Collector
Collects news from RSS feeds configured in feeds.yaml
Saves with source_type='rss' to database
"""
import sys
import os
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

import feedparser
import yaml
from dateutil import parser as dtparser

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


class RSSCollector:
    """
    Independent RSS Feed Collector
    
    Collects news articles from RSS feeds only.
    Does NOT scrape web pages - relies on RSS feed content.
    """
    
    def __init__(self, db, feeds_file: str = "app/feeds.yaml"):
        """
        Initialize RSS Collector
        
        Args:
            db: Database instance
            feeds_file: Path to RSS feeds configuration
        """
        self.db = db
        self.nlp = NLPModel()
        self.lang_processor = MultilingualProcessor()
        self.feeds = self._load_feeds(feeds_file)
        
        logger.info(f"RSS Collector initialized with {len(self.feeds)} feeds")
    
    def _load_feeds(self, path: str) -> List[Dict[str, Any]]:
        """Load RSS feeds from YAML configuration"""
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                feeds = data.get("feeds", [])
                logger.info(f"Loaded {len(feeds)} RSS feeds from {path}")
                return feeds
        except FileNotFoundError:
            logger.error(f"Feeds file not found: {path}")
            return []
        except Exception as e:
            logger.error(f"Error loading feeds: {e}")
            return []
    
    def _parse_date(self, entry: Dict[str, Any]) -> Optional[datetime]:
        """Extract publish date from RSS entry"""
        candidates = [
            entry.get("published"),
            entry.get("updated"),
            entry.get("pubDate"),
        ]
        for c in candidates:
            if not c:
                continue
            try:
                return dtparser.parse(c)
            except Exception:
                continue
        return None
    
    def _entry_to_article(self, feed_meta: Dict[str, Any], entry: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert RSS entry to article dictionary
        
        Args:
            feed_meta: Feed metadata (name, language, region, etc.)
            entry: RSS entry from feedparser
            
        Returns:
            Article dictionary ready for database insertion
        """
        url = entry.get("link") or entry.get("id")
        title = entry.get("title") or ""
        summary = entry.get("summary") or entry.get("description") or ""
        content = summary  # RSS feeds typically provide summary, not full content
        source = feed_meta.get("name")
        region = feed_meta.get("region")
        language = feed_meta.get("language")
        feed_script = feed_meta.get("script")
        published_at = self._parse_date(entry)

        # Auto-detect language and script from content
        detected_lang = None
        detected_script = None
        lang_confidence = None
        full_text = f"{title}\n\n{summary}"
        
        if full_text.strip():
            lang_result = self.lang_processor.detect_language(full_text)
            detected_lang = lang_result.get("code")
            detected_script = lang_result.get("script")
            lang_confidence = lang_result.get("confidence")
            
            # Use detected language if feed didn't specify or if confidence is high
            if not language or (lang_confidence and lang_confidence > 0.85):
                language = detected_lang or language
        
        # Translate non-English content to English for NLP processing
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
                logger.info(f"Successfully translated {language} article: {title[:50]}")
            else:
                logger.debug("Translation not available, using original text for NLP")

        # Stage 2: quick GoI keyword pre-filter on original text (title+summary)
        prelim_goi = stage2_keyword_filter(full_text, detected_lang or language)

        # NLP analysis (on English text or translated text)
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
                
                # Sentiment
                sentiment_label = nlp_result.get("sentiment", {}).get("label")
                sentiment_score = nlp_result.get("sentiment", {}).get("score")
                sentiment_polarity = nlp_result.get("sentiment", {}).get("polarity")
                
                sentiment_label = normalize_sentiment(sentiment_label)
                
                # Topics
                topic_labels = nlp_result.get("topics", [])
                
                # Entities (generic NER)
                entities = nlp_result.get("entities", [])
                
                # Stage 3: Full GoI classification on English/translated text
                if prelim_goi:
                    goi_data = classify_goi_relevance(text_for_nlp)
                    is_goi = goi_data.get("is_goi", False)
                    relevance_score = goi_data.get("relevance_score", 0.0)
                    goi_ministries = goi_data.get("ministries", [])
                    goi_schemes = goi_data.get("schemes", [])
                    goi_entities = goi_data.get("entities", [])
                    goi_matched_terms = goi_data.get("matched_terms", [])
                
                logger.debug(f"NLP complete - Sentiment: {sentiment_label}, GoI: {is_goi}")
                
            except Exception as e:
                logger.error(f"NLP processing failed for {url}: {e}")

        # Compute unique hash for deduplication
        article_hash = compute_article_hash(url, title)

        return {
            "url": url,
            "title": title,
            "summary": summary,
            "content": content,
            "source": source,
            "source_type": "rss",  # ✅ Mark as RSS-sourced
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
    
    def collect_from_feed(self, feed_meta: Dict[str, Any]) -> int:
        """
        Collect articles from a single RSS feed
        
        Args:
            feed_meta: Feed metadata dictionary
            
        Returns:
            Number of new articles collected
        """
        feed_url = feed_meta.get("url")
        feed_name = feed_meta.get("name", "Unknown")
        
        if not feed_url:
            logger.warning(f"No URL for feed: {feed_name}")
            return 0
        
        logger.info(f"Collecting from RSS feed: {feed_name} ({feed_url})")
        
        try:
            # Parse RSS feed
            feed = feedparser.parse(feed_url)
            
            if feed.bozo:  # Feed parsing error
                logger.warning(f"RSS parsing warning for {feed_name}: {feed.bozo_exception}")
            
            entries = feed.entries
            logger.info(f"Found {len(entries)} entries in {feed_name}")
            
            new_count = 0
            with self.db.get_session() as session:
                for entry in entries:
                    try:
                        article_data = self._entry_to_article(feed_meta, entry)
                        
                        # Check if article already exists (by hash)
                        existing = session.query(Article).filter_by(hash=article_data["hash"]).first()
                        if existing:
                            logger.debug(f"Skipping duplicate: {article_data['title'][:50]}")
                            continue
                        
                        # Save new article
                        article = Article(**article_data)
                        session.add(article)
                        new_count += 1
                        logger.info(f"✅ Saved: {article_data['title'][:70]} ({article_data['language']})")
                        
                    except Exception as e:
                        logger.error(f"Error processing entry from {feed_name}: {e}")
                        continue
                
                session.commit()
            
            logger.info(f"Collected {new_count} new articles from {feed_name}")
            return new_count
            
        except Exception as e:
            logger.error(f"Failed to collect from {feed_name}: {e}")
            return 0
    
    def collect_all(self) -> Dict[str, Any]:
        """
        Collect from all configured RSS feeds
        
        Returns:
            Statistics dictionary
        """
        logger.info("=" * 70)
        logger.info("Starting RSS Collection")
        logger.info("=" * 70)
        
        start_time = datetime.now()
        total_new = 0
        successful_feeds = 0
        failed_feeds = 0
        
        for feed_meta in self.feeds:
            try:
                new_count = self.collect_from_feed(feed_meta)
                total_new += new_count
                successful_feeds += 1
            except Exception as e:
                logger.error(f"Failed to process feed {feed_meta.get('name')}: {e}")
                failed_feeds += 1
        
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        stats = {
            "total_feeds": len(self.feeds),
            "successful_feeds": successful_feeds,
            "failed_feeds": failed_feeds,
            "total_new_articles": total_new,
            "duration_seconds": duration,
            "source_type": "rss"
        }
        
        logger.info("=" * 70)
        logger.info("RSS Collection Complete")
        logger.info(f"Total Feeds: {stats['total_feeds']}")
        logger.info(f"Successful: {stats['successful_feeds']}")
        logger.info(f"Failed: {stats['failed_feeds']}")
        logger.info(f"New Articles: {stats['total_new_articles']}")
        logger.info(f"Duration: {stats['duration_seconds']:.2f}s")
        logger.info("=" * 70)
        
        return stats


def main():
    """Main entry point for RSS collector"""
    logger.info("NewsScope India - Independent RSS Collector")
    logger.info("This collector ONLY processes RSS feeds (not web scraping)")
    
    # Initialize database
    db = get_database()
    
    # Create collector
    collector = RSSCollector(db)
    
    # Run collection
    stats = collector.collect_all()
    
    # Show database statistics
    with db.get_session() as session:
        total_articles = session.query(Article).count()
        rss_articles = session.query(Article).filter_by(source_type='rss').count()
        
        logger.info(f"\nDatabase Statistics:")
        logger.info(f"Total articles: {total_articles}")
        logger.info(f"RSS articles: {rss_articles}")
        
        # Language distribution
        from sqlalchemy import func
        lang_stats = session.query(
            Article.language, 
            func.count(Article.id)
        ).filter_by(source_type='rss').group_by(Article.language).all()
        
        logger.info("\nRSS Articles by Language:")
        for lang, count in sorted(lang_stats, key=lambda x: x[1], reverse=True):
            logger.info(f"  {lang or 'Unknown'}: {count}")


if __name__ == "__main__":
    main()
