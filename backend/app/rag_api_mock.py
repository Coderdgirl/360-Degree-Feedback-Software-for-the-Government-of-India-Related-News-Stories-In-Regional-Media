"""
Temporary mock RAG API endpoints - Works without LangChain
This provides basic functionality while LangChain dependencies are being fixed
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from .auth import get_current_user
from .database import get_database

router = APIRouter(prefix="/rag", tags=["rag"])


class QueryRequest(BaseModel):
    question: str
    language: str = "en"
    k: int = 5


class Source(BaseModel):
    article_id: str
    url: str
    source: str
    published_at: Optional[str] = None
    language: str
    sentiment: Optional[str] = None
    ministries: Optional[List[str]] = []
    schemes: Optional[List[str]] = []


class QueryResponse(BaseModel):
    answer: str
    sources: List[Source]
    confidence: float


@router.get("/status")
async def get_status(current_user: dict = Depends(get_current_user)):
    """Get RAG system status"""
    return {
        "initialized": False,
        "error": True,
        "message": "RAG system is temporarily disabled. LangChain dependencies need to be installed.",
        "total_documents": 0,
        "last_updated": None
    }


@router.post("/build")
async def build_vector_store(
    days: int = 30,
    force_rebuild: bool = False,
    current_user: dict = Depends(get_current_user)
):
    """Build vector store (mock)"""
    return {
        "success": False,
        "message": "RAG system is temporarily disabled. Please install LangChain dependencies first.",
        "documents_processed": 0
    }


@router.get("/suggestions")
async def get_suggestions(
    language: str = "en",
    current_user: dict = Depends(get_current_user)
):
    """Get query suggestions based on recent news"""
    suggestions_en = [
        "What are the latest government initiatives?",
        "Summarize recent policy announcements",
        "What schemes were launched this week?",
        "Show me trending government news"
    ]
    
    suggestions_hi = [
        "हाल की सरकारी पहल क्या हैं?",
        "हालिया नीति घोषणाओं का सारांश दें",
        "इस सप्ताह कौन सी योजनाएं शुरू की गईं?",
        "ट्रेंडिंग सरकारी समाचार दिखाएं"
    ]
    
    return {
        "suggestions": suggestions_hi if language == "hi" else suggestions_en
    }


@router.get("/quick-insights")
async def get_quick_insights(
    days: int = 7,
    current_user: dict = Depends(get_current_user)
):
    """Get quick insights from recent news"""
    db = get_database()
    
    try:
        # Get recent articles
        from datetime import datetime, timedelta
        from sqlalchemy import func
        from .database import Article
        
        since = datetime.utcnow() - timedelta(days=days)
        
        with db.get_session() as session:
            # Get sentiment distribution
            sentiment_dist = dict(
                session.query(
                    Article.sentiment_label,
                    func.count(Article.id)
                )
                .filter(Article.collected_at >= since)
                .filter(Article.is_goi == True)
                .group_by(Article.sentiment_label)
                .all()
            )
            
            # Get top ministries
            from sqlalchemy import func as sql_func
            ministry_counts = {}
            articles = session.query(Article).filter(
                Article.collected_at >= since,
                Article.is_goi == True,
                Article.goi_ministries != None
            ).all()
            
            for article in articles:
                for ministry in (article.goi_ministries or []):
                    ministry_counts[ministry] = ministry_counts.get(ministry, 0) + 1
            
            top_ministries = sorted(ministry_counts.items(), key=lambda x: x[1], reverse=True)[:5]
            
            # Mock top topics (you can enhance this)
            top_topics = [
                ("Government Schemes", sentiment_dist.get('positive', 0)),
                ("Policy Updates", sentiment_dist.get('neutral', 0)),
                ("Infrastructure", int(sum(sentiment_dist.values()) * 0.3))
            ]
            
            return {
                "sentiment_distribution": sentiment_dist,
                "top_ministries": top_ministries,
                "top_topics": top_topics,
                "total_articles": sum(sentiment_dist.values())
            }
            
    except Exception as e:
        return {
            "sentiment_distribution": {"positive": 0, "neutral": 0, "negative": 0},
            "top_ministries": [],
            "top_topics": [],
            "total_articles": 0
        }


@router.post("/query")
async def query_rag(
    request: QueryRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Query the RAG system (mock version - returns basic keyword search)
    """
    print(f"[RAG QUERY] Received question: {request.question}")
    print(f"[RAG QUERY] Language: {request.language}, K: {request.k}")
    
    db = get_database()
    
    try:
        from datetime import datetime, timedelta
        from sqlalchemy import or_, func
        from .database import Article
        
        # Simple keyword search as fallback
        keywords = request.question.lower().split()
        print(f"[RAG QUERY] Extracted keywords: {keywords}")
        
        with db.get_session() as session:
            # Search in title and content
            query = session.query(Article).filter(Article.is_goi == True)
            
            # Build search conditions
            conditions = []
            for keyword in keywords[:3]:  # Limit to first 3 keywords
                conditions.append(Article.title.ilike(f"%{keyword}%"))
                conditions.append(Article.content.ilike(f"%{keyword}%"))
            
            if conditions:
                query = query.filter(or_(*conditions))
            
            # Get recent articles
            articles = query.order_by(Article.collected_at.desc()).limit(request.k).all()
            
            if not articles:
                print(f"[RAG QUERY] No articles found for keywords: {keywords}")
                return QueryResponse(
                    answer=f"I couldn't find specific information about '{request.question}'. The RAG system is currently being set up. Please try searching in the News Feed tab, or ask a different question.",
                    sources=[],
                    confidence=0.0
                )
            
            print(f"[RAG QUERY] Found {len(articles)} articles")
            
            # Build sources
            sources = []
            for article in articles:
                sources.append(Source(
                    article_id=str(article.id),
                    url=article.url,
                    source=article.source,
                    published_at=article.published_at.isoformat() if article.published_at else None,
                    language=article.language,
                    sentiment=article.sentiment_label,
                    ministries=article.goi_ministries or [],
                    schemes=article.goi_schemes or []
                ))
            
            # Create a simple answer from articles
            answer_parts = []
            for i, article in enumerate(articles[:3], 1):
                snippet = (article.title or article.summary or article.content or "")[:200]
                answer_parts.append(f"{i}. {snippet}")
            
            answer = f"Based on recent government news, here's what I found:\n\n" + "\n\n".join(answer_parts)
            answer += f"\n\nNote: This is a keyword-based search. Full RAG capabilities are being set up."
            
            print(f"[RAG QUERY] Generated answer with {len(sources)} sources")
            print(f"[RAG QUERY] Answer preview: {answer[:100]}...")
            
            return QueryResponse(
                answer=answer,
                sources=sources,
                confidence=0.6
            )
            
    except Exception as e:
        print(f"[RAG QUERY ERROR] {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


@router.get("/summary")
async def get_summary(
    days: int = 7,
    current_user: dict = Depends(get_current_user)
):
    """Get a summary of recent news"""
    db = get_database()
    
    try:
        from datetime import datetime, timedelta
        from .database import Article
        
        since = datetime.utcnow() - timedelta(days=days)
        
        with db.get_session() as session:
            articles = session.query(Article).filter(
                Article.collected_at >= since,
                Article.is_goi == True
            ).order_by(Article.collected_at.desc()).limit(50).all()
            
            if not articles:
                return {
                    "summary": "No recent government news found.",
                    "article_count": 0
                }
            
            # Group by sentiment
            positive = sum(1 for a in articles if a.sentiment_label == 'positive')
            neutral = sum(1 for a in articles if a.sentiment_label == 'neutral')
            negative = sum(1 for a in articles if a.sentiment_label == 'negative')
            
            summary = f"In the last {days} days, there have been {len(articles)} government-related news articles. "
            summary += f"Sentiment: {positive} positive, {neutral} neutral, {negative} negative. "
            
            # Top ministries
            ministry_counts = {}
            for article in articles:
                for ministry in (article.goi_ministries or []):
                    ministry_counts[ministry] = ministry_counts.get(ministry, 0) + 1
            
            if ministry_counts:
                top_ministry = max(ministry_counts.items(), key=lambda x: x[1])
                summary += f"Most active ministry: {top_ministry[0]} ({top_ministry[1]} articles). "
            
            return {
                "summary": summary,
                "article_count": len(articles),
                "timeframe_days": days
            }
            
    except Exception as e:
        return {
            "summary": f"Error generating summary: {str(e)}",
            "article_count": 0
        }
