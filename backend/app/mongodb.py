from __future__ import annotations
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
import uuid

from pymongo import MongoClient, ASCENDING, DESCENDING  # type: ignore
from pymongo.database import Database as MongoDatabase  # type: ignore

from .config import settings


class MongoDBRepository:
    def __init__(self, uri: Optional[str] = None, db_name: Optional[str] = None):
        self.client = MongoClient(uri or settings.MONGODB_URI)
        self.db: MongoDatabase = self.client[db_name or settings.MONGODB_DB]
        self.articles = self.db.articles
        self._ensure_indexes()

    def _ensure_indexes(self):
        """Create indexes for better query performance."""
        self.articles.create_index([("url", ASCENDING)], unique=True)
        self.articles.create_index([("hash", ASCENDING)], unique=True)
        self.articles.create_index([("published_at", DESCENDING)])
        self.articles.create_index([("collected_at", DESCENDING)])
        self.articles.create_index([("sentiment_label", ASCENDING)])
        self.articles.create_index([("region", ASCENDING)])
        self.articles.create_index([("source", ASCENDING)])
        self.articles.create_index([("topic_labels", ASCENDING)])

    def upsert_article(self, data: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
        """Insert or update article by URL/hash. Returns (article, created)."""
        # Convert datetime to ISO string for MongoDB
        if "published_at" in data and isinstance(data["published_at"], datetime):
            data["published_at"] = data["published_at"].isoformat()
        if "collected_at" in data and isinstance(data["collected_at"], datetime):
            data["collected_at"] = data["collected_at"].isoformat()
        
        # Ensure ID exists
        if "id" not in data:
            data["id"] = str(uuid.uuid4())
        
        existing = self.articles.find_one(
            {"$or": [{"url": data["url"]}, {"hash": data["hash"]}]}
        )
        
        if existing:
            # Update existing
            data["_id"] = existing["_id"]
            self.articles.replace_one({"_id": existing["_id"]}, data)
            return data, False
        else:
            # Insert new
            self.articles.insert_one(data)
            return data, True

    def list_articles(
        self,
        limit: int = 50,
        offset: int = 0,
        sentiment: Optional[str] = None,
        region: Optional[str] = None,
        category: Optional[str] = None,
        source: Optional[str] = None,
        language: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        q: Optional[str] = None,
        goi_only: bool = False,
    ) -> Tuple[List[Dict[str, Any]], int]:
        import logging
        logger = logging.getLogger(__name__)
        
        query = {}
        
        # Log incoming filters
        logger.info(f"[FILTER] MongoDB incoming params: sentiment={sentiment}, region={region}, category={category}, source={source}, language={language}, goi_only={goi_only}")
        
        if goi_only:
            query["is_goi"] = True
        
        # Normalize sentiment filter (case-insensitive)
        if sentiment:
            query["sentiment_label"] = {"$regex": f"^{sentiment}$", "$options": "i"}
            logger.info(f"[FILTER] Applied sentiment filter: {sentiment}")
        
        # Region filter - case-insensitive partial match
        if region:
            query["region"] = {"$regex": region, "$options": "i"}
            logger.info(f"[FILTER] Applied region filter: {region}")
        
        if source:
            query["source"] = source
            logger.info(f"[FILTER] Applied source filter: {source}")
        
        # Language filter - check both language and detected_language fields
        if language:
            query["$or"] = [
                {"language": language},
                {"detected_language": language}
            ]
            logger.info(f"[FILTER] Applied language filter: {language}")
        
        # Category filter - search in topic_labels array
        if category:
            query["topic_labels"] = {"$in": [category]}
            logger.info(f"[FILTER] Applied category filter: {category}")
        
        # Search filter - case-insensitive search in title, summary, content
        if q:
            search_query = [
                {"title": {"$regex": q, "$options": "i"}},
                {"summary": {"$regex": q, "$options": "i"}},
                {"content": {"$regex": q, "$options": "i"}},
            ]
            if "$or" in query:
                # Combine with existing $or (language filter)
                query["$and"] = [{"$or": query.pop("$or")}, {"$or": search_query}]
            else:
                query["$or"] = search_query
            logger.info(f"[FILTER] Applied search filter: {q}")
        
        if date_from:
            query.setdefault("published_at", {})["$gte"] = date_from.isoformat()
        if date_to:
            query.setdefault("published_at", {})["$lte"] = date_to.isoformat()
        
        # Log the final MongoDB query
        logger.info(f"[FILTER] MongoDB query: {query}")
        
        total = self.articles.count_documents(query)
        logger.info(f"[FILTER] Total matching documents: {total}")
        
        rows = list(
            self.articles.find(query)
            .sort("published_at", DESCENDING)
            .skip(offset)
            .limit(limit)
        )
        logger.info(f"[FILTER] Returned {len(rows)} documents")
        
        # Convert MongoDB documents to dicts and parse dates
        for row in rows:
            row.pop("_id", None)  # Remove MongoDB ID
            if "published_at" in row and isinstance(row["published_at"], str):
                try:
                    from dateutil import parser as dtparser
                    row["published_at"] = dtparser.parse(row["published_at"])
                except:
                    pass
            if "collected_at" in row and isinstance(row["collected_at"], str):
                try:
                    from dateutil import parser as dtparser
                    row["collected_at"] = dtparser.parse(row["collected_at"])
                except:
                    pass
        
        return rows, total

    def analytics_sentiment(self) -> List[Dict[str, Any]]:
        pipeline = [
            {"$group": {"_id": "$sentiment_label", "count": {"$sum": 1}}},
            {"$project": {"sentiment": "$_id", "count": 1, "_id": 0}},
        ]
        results = list(self.articles.aggregate(pipeline))
        for r in results:
            if not r.get("sentiment"):
                r["sentiment"] = "unknown"
        return results

    def analytics_category(self) -> List[Dict[str, Any]]:
        pipeline = [
            {"$unwind": "$topic_labels"},
            {"$group": {"_id": "$topic_labels", "count": {"$sum": 1}}},
            {"$project": {"category": "$_id", "count": 1, "_id": 0}},
            {"$sort": {"count": -1}},
            {"$limit": 50},
        ]
        return list(self.articles.aggregate(pipeline))

    def analytics_region(self) -> List[Dict[str, Any]]:
        pipeline = [
            {"$group": {"_id": "$region", "count": {"$sum": 1}}},
            {"$project": {"region": "$_id", "count": 1, "_id": 0}},
            {"$sort": {"count": -1}},
        ]
        results = list(self.articles.aggregate(pipeline))
        for r in results:
            if not r.get("region"):
                r["region"] = "unknown"
        return results

    def analytics_sources(self) -> List[Dict[str, Any]]:
        pipeline = [
            {"$group": {"_id": "$source", "count": {"$sum": 1}}},
            {"$project": {"source": "$_id", "count": 1, "_id": 0}},
            {"$sort": {"count": -1}},
        ]
        results = list(self.articles.aggregate(pipeline))
        for r in results:
            if not r.get("source"):
                r["source"] = "unknown"
        return results
