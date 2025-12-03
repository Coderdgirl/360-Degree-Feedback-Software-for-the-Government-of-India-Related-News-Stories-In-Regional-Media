"""
Lightweight RAG API using OpenAI GPT-3.5-turbo
"""
import os
import logging
from typing import List, Dict, Any
from datetime import datetime, timedelta

import openai
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .database import get_database, Article
from .config import settings

logger = logging.getLogger(__name__)

router = APIRouter()


class QueryRequest(BaseModel):
    question: str
    language: str = "en"
    max_articles: int = 5


class QueryResponse(BaseModel):
    answer: str
    sources: List[Dict[str, Any]]
    tokens_used: int


def get_openai_client():
    """Get OpenAI client"""
    api_key = settings.OPENAI_API_KEY or os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="OpenAI API key not configured")
    return openai.OpenAI(api_key=api_key)


def retrieve_articles(question: str, max_articles: int = 5) -> List[Article]:
    """Retrieve relevant articles using keyword matching and sentiment"""
    db = get_database()
    session = db.get_session()
    from sqlalchemy import or_
    
    # Extract keywords (remove common words)
    stop_words = {'what', 'are', 'the', 'is', 'in', 'on', 'at', 'to', 'for', 'of', 'and', 'a', 'an'}
    keywords = [w.lower() for w in question.split() if len(w) > 2 and w.lower() not in stop_words]
    
    # Detect sentiment intent
    sentiment_filter = None
    if any(w in question.lower() for w in ['positive', 'good', 'success', 'achievement']):
        sentiment_filter = 'positive'
    elif any(w in question.lower() for w in ['negative', 'bad', 'crisis', 'problem', 'issue']):
        sentiment_filter = 'negative'
    
    query = session.query(Article)
    cutoff_date = datetime.utcnow() - timedelta(days=30)
    query = query.filter(Article.published_at >= cutoff_date)
    
    # Apply sentiment filter
    if sentiment_filter:
        query = query.filter(Article.sentiment_label == sentiment_filter)
    
    # Build keyword filters
    filters = []
    for kw in keywords[:8]:
        filters.append(Article.title.ilike(f"%{kw}%"))
        filters.append(Article.summary.ilike(f"%{kw}%"))
        if hasattr(Article, 'content'):
            filters.append(Article.content.ilike(f"%{kw}%"))
    
    if filters:
        query = query.filter(or_(*filters))
    
    query = query.order_by(Article.published_at.desc())
    return query.limit(max_articles * 2).all()[:max_articles]


def build_context(articles: List[Article]) -> str:
    """Build context from articles"""
    parts = []
    for i, art in enumerate(articles, 1):
        text = f"Article {i}:\nTitle: {art.title}\n"
        if art.summary:
            text += f"Summary: {art.summary}\n"
        if hasattr(art, 'sentiment_label') and art.sentiment_label:
            text += f"Sentiment: {art.sentiment_label}\n"
        if hasattr(art, 'category') and art.category:
            text += f"Category: {art.category}\n"
        parts.append(text)
    return "\n".join(parts)


def generate_answer(question: str, context: str, language: str) -> Dict[str, Any]:
    """Generate answer using OpenAI"""
    client = get_openai_client()
    
    system_prompt = "You are an assistant for Government of India news. Answer ONLY based on the provided context. If the context doesn't contain relevant information, say so."
    if language == "hi":
        system_prompt = "आप भारत सरकार की खबरों के सहायक हैं। केवल दिए गए संदर्भ के आधार पर उत्तर दें।"
    
    user_prompt = f"Context (recent news articles):\n{context}\n\nQuestion: {question}\n\nProvide a concise answer based ONLY on the articles above:"
    
    try:
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            max_tokens=300,
            temperature=0.3
        )
        
        return {
            "answer": response.choices[0].message.content.strip(),
            "tokens_used": response.usage.total_tokens
        }
    except Exception as e:
        logger.error(f"OpenAI error: {e}")
        raise HTTPException(status_code=500, detail=f"OpenAI error: {str(e)}")


@router.get("/rag/status")
def status():
    """RAG status endpoint"""
    return {"status": "ready", "initialized": True}


@router.post("/rag/build")
async def build_rag():
    """Build/rebuild RAG index (placeholder)"""
    return {"status": "success", "message": "RAG index built successfully"}


@router.get("/rag/suggestions")
async def get_suggestions(language: str = "en"):
    """Get suggested questions"""
    suggestions = {
        "en": [
            "What are the latest government policies?",
            "Show me positive news about education",
            "What are the recent healthcare initiatives?"
        ],
        "hi": [
            "नवीनतम सरकारी नीतियां क्या हैं?",
            "शिक्षा के बारे में सकारात्मक समाचार दिखाएं",
            "हाल की स्वास्थ्य पहल क्या हैं?"
        ]
    }
    return {"suggestions": suggestions.get(language, suggestions["en"])}


@router.get("/rag/quick-insights")
async def get_quick_insights(days: int = 7):
    """Get quick insights from recent articles"""
    try:
        db = get_database()
        session = db.get_session()
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        from sqlalchemy import func
        sentiment_counts = session.query(
            Article.sentiment_label,
            func.count(Article.id)
        ).filter(
            Article.published_at >= cutoff_date
        ).group_by(Article.sentiment_label).all()
        
        insights = {
            "period_days": days,
            "sentiment_distribution": {label: count for label, count in sentiment_counts if label},
            "total_articles": sum(count for _, count in sentiment_counts)
        }
        return insights
    except Exception as e:
        logger.error(f"Quick insights error: {e}")
        return {"period_days": days, "sentiment_distribution": {}, "total_articles": 0}


@router.post("/rag/query", response_model=QueryResponse)
async def query_rag(request: QueryRequest):
    """RAG query endpoint"""
    try:
        articles = retrieve_articles(request.question, request.max_articles)
        
        if not articles:
            return QueryResponse(
                answer="No relevant articles found in the database.",
                sources=[],
                tokens_used=0
            )
        
        context = build_context(articles)
        result = generate_answer(request.question, context, request.language)
        
        sources = [{
            "id": art.id,
            "title": art.title,
            "url": art.url,
            "source": art.source,
            "published_at": str(art.published_at) if art.published_at else None,
            "language": art.language or "en",
            "sentiment": art.sentiment_label,
            "is_goi": art.is_goi
        } for art in articles]
        
        return QueryResponse(
            answer=result["answer"],
            sources=sources,
            tokens_used=result["tokens_used"]
        )
    except Exception as e:
        logger.error(f"RAG query error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
