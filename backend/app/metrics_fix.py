"""Direct metrics endpoint that bypasses the broken one"""
from fastapi import APIRouter, Depends
from sqlalchemy import func, text
from datetime import datetime, timedelta
from .database import get_database, Article

router = APIRouter()

@router.get("/metrics-fixed")
async def metrics_fixed(db = Depends(get_database)):
    """Working metrics endpoint"""
    with db.get_session() as session:
        session.execute(text("SET statement_timeout = '10s'"))
        
        goi_count = session.query(func.count(Article.id)).filter(Article.is_goi == True).scalar() or 0
        total_articles = goi_count if goi_count > 0 else (session.query(func.count(Article.id)).scalar() or 0)
        use_goi_filter = goi_count > 0
        
        yesterday = datetime.utcnow() - timedelta(days=1)
        recent_query = session.query(Article).filter(Article.collected_at >= yesterday)
        if use_goi_filter:
            recent_query = recent_query.filter(Article.is_goi == True)
        recent_articles = recent_query.count()
        
        lang_query = session.query(Article.language, func.count(Article.id).label('count')).filter(Article.language.isnot(None))
        if use_goi_filter:
            lang_query = lang_query.filter(Article.is_goi == True)
        lang_data = lang_query.group_by(Article.language).all()
        language_distribution = [{"language": lang or "Unknown", "count": count} for lang, count in lang_data]
        
        seven_days_ago = datetime.utcnow() - timedelta(days=6)
        sentiment_query = session.query(
            func.date(Article.collected_at).label('day'),
            Article.sentiment_label,
            func.count(Article.id).label('count')
        ).filter(Article.collected_at >= seven_days_ago, Article.sentiment_label.isnot(None))
        if use_goi_filter:
            sentiment_query = sentiment_query.filter(Article.is_goi == True)
        daily_sentiment = sentiment_query.group_by(func.date(Article.collected_at), Article.sentiment_label).order_by(func.date(Article.collected_at).asc()).all()
        
        day_map = {}
        for i in range(7):
            day = (datetime.utcnow() - timedelta(days=6 - i)).date()
            day_map[str(day)] = {"date": str(day), "positive": 0, "neutral": 0, "negative": 0}
        
        for day, sent, count in daily_sentiment:
            day_key = str(day)
            if day_key in day_map:
                label = (sent or "neutral").lower()
                if label in ("positive", "neutral", "negative"):
                    day_map[day_key][label] += int(count)
        
        sentiment_trends = list(day_map.values())
        
        avg_query = session.query(func.avg(Article.sentiment_score)).filter(Article.sentiment_score.isnot(None))
        if use_goi_filter:
            avg_query = avg_query.filter(Article.is_goi == True)
        avg_sentiment = float(avg_query.scalar() or 0.0)
        
        return {
            "totalArticles": total_articles,
            "todayArticles": recent_articles,
            "averageSentiment": avg_sentiment,
            "topCategories": [],
            "languageDistribution": language_distribution,
            "sentimentTrends": sentiment_trends,
            "totalChangePercent": None,
            "todayChangePercent": None
        }
