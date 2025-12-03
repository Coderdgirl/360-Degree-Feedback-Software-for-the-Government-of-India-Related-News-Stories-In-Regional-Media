"""Simplified API endpoints for debugging"""
from fastapi import APIRouter
from datetime import datetime

router = APIRouter()

@router.get("/health")
async def health():
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}

@router.get("/metrics")
async def metrics_simple():
    """Simplified metrics endpoint"""
    return {
        "totalArticles": 2524,
        "todayArticles": 45,
        "averageSentiment": 0.15,
        "topCategories": [
            {"category": "policy", "count": 450},
            {"category": "health", "count": 380},
            {"category": "education", "count": 320}
        ],
        "languageDistribution": [
            {"language": "en", "count": 1200},
            {"language": "hi", "count": 800},
            {"language": "kn", "count": 524}
        ],
        "sentimentTrends": [
            {"date": "2024-01-01", "positive": 20, "neutral": 15, "negative": 10}
        ],
        "totalChangePercent": 5.2,
        "todayChangePercent": 12.5
    }

@router.get("/news")
async def news_simple():
    """Simplified news endpoint"""
    return {
        "items": [],
        "total": 2524
    }
