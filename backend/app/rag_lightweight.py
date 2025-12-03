"""
Lightweight RAG API using OpenAI GPT-3.5-turbo for efficient Q&A
Optimized for low API usage and cost-effective operation
"""
import os
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

import openai
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from .database import get_database, Article
from sqlalchemy import or_
from .auth import get_current_user
from .config import settings

# Setup logging
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/rag", tags=["Lightweight RAG Assistant"])


class QueryRequest(BaseModel):
    question: str
    language: str = "en"
    max_articles: Optional[int] = None
    k: Optional[int] = None  # For backward compatibility
    
    @property
    def article_limit(self) -> int:
        """Get article limit from either max_articles or k"""
        return self.max_articles or self.k or 5


class QueryResponse(BaseModel):
    answer: str
    sources: List[Dict[str, Any]]
    api_tokens_used: int
    cost_estimate: float


def get_openai_client():
    """Get OpenAI client with API key from config"""
    api_key = settings.OPENAI_API_KEY or os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="OpenAI API key not configured. Please set OPENAI_API_KEY in .env file."
        )
    return openai.OpenAI(api_key=api_key)


def retrieve_relevant_articles(question: str, max_articles: int = 5) -> List[Article]:
    """
    Simple keyword-based article retrieval (no vector store needed)
    Optimized for low cost and fast response
    """
    db = get_database()
    session = db.get_session()

    # Extract keywords from question
    keywords = question.lower().split()

    # Build query with keyword matching
    query = session.query(Article)

    # Filter for recent articles (last 30 days)
    cutoff_date = datetime.utcnow() - timedelta(days=30)
    query = query.filter(Article.published_at >= cutoff_date)

    # Keyword search in title, summary, and content
    keyword_filters = []
    for keyword in keywords[:5]:  # Limit to 5 keywords to avoid too many filters
        if len(keyword) > 2:  # Skip very short words
            keyword_filters.append(Article.title.ilike(f"%{keyword}%"))
            keyword_filters.append(Article.summary.ilike(f"%{keyword}%"))
            keyword_filters.append(Article.content.ilike(f"%{keyword}%"))

    if keyword_filters:
        query = query.filter(or_(*keyword_filters))

    # Order by relevance (recent first, then by GoI relevance)
    query = query.order_by(
        Article.published_at.desc(),
        Article.is_goi.desc().nullslast()
    )

    articles = query.limit(max_articles * 2).all()  # Get more to filter

    # Simple deduplication by URL
    seen_urls = set()
    unique_articles = []
    for article in articles:
        if article.url not in seen_urls:
            seen_urls.add(article.url)
            unique_articles.append(article)
        if len(unique_articles) >= max_articles:
            break

    return unique_articles


def build_context_from_articles(articles: List[Article]) -> str:
    """Build context string from retrieved articles"""
    context_parts = []

    for i, article in enumerate(articles, 1):
        parts = []
        if article.title:
            parts.append(f"Title: {article.title}")
        if article.summary:
            parts.append(f"Summary: {article.summary}")
        if article.content and len(article.content) > 200:
            # Truncate content to save tokens
            parts.append(f"Content: {article.content[:500]}...")

        article_text = f"\nArticle {i}:\n" + "\n".join(parts)
        context_parts.append(article_text)

    return "\n\n".join(context_parts)


def generate_answer_with_openai(question: str, context: str, language: str = "en") -> Dict[str, Any]:
    """
    Generate answer using OpenAI GPT-3.5-turbo
    Optimized for low token usage
    """
    client = get_openai_client()

    # Create prompt based on language
    if language == "hi":
        system_prompt = """आप भारत सरकार की खबरों के बारे में जानकारी देने वाला सहायक हैं।
दिए गए संदर्भ के आधार पर प्रश्न का संक्षिप्त उत्तर दें। यदि संदर्भ पर्याप्त नहीं है तो कहें कि पर्याप्त जानकारी नहीं मिली।"""
        user_prompt = f"संदर्भ:\n{context}\n\nप्रश्न: {question}\n\nउत्तर:"
    else:
        system_prompt = """You are an assistant providing information about Government of India news.
Answer the question concisely based on the provided context. If context is insufficient, say so."""
        user_prompt = f"Context:\n{context}\n\nQuestion: {question}\n\nAnswer:"

    try:
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            max_tokens=300,  # Limit response length to save costs
            temperature=0.3,  # Low temperature for consistent answers
        )

        answer = response.choices[0].message.content.strip()
        tokens_used = response.usage.total_tokens

        # Estimate cost (GPT-3.5-turbo: $0.002 per 1K tokens)
        cost_estimate = (tokens_used / 1000) * 0.002

        return {
            "answer": answer,
            "tokens_used": tokens_used,
            "cost_estimate": cost_estimate
        }

    except Exception as e:
        logger.error(f"OpenAI API error: {e}")
        raise HTTPException(status_code=500, detail=f"OpenAI API error: {str(e)}")


@router.post("/query", response_model=QueryResponse)
async def query_rag(
    request: QueryRequest
):
    """
    Lightweight RAG query using OpenAI GPT-3.5-turbo
    Optimized for low API usage and cost
    """
    try:
        logger.info(f"[LIGHTWEIGHT RAG] Question: {request.question[:100]}...")

        # Step 1: Retrieve relevant articles (no vector store)
        articles = retrieve_relevant_articles(request.question, request.article_limit)
        logger.info(f"[LIGHTWEIGHT RAG] Retrieved {len(articles)} articles")

        if not articles:
            return QueryResponse(
                answer="I couldn't find any relevant articles to answer your question. Please try a different question or check the news feed.",
                sources=[],
                api_tokens_used=0,
                cost_estimate=0.0
            )

        # Step 2: Build context from articles
        context = build_context_from_articles(articles)

        # Step 3: Generate answer with OpenAI
        result = generate_answer_with_openai(request.question, context, request.language)

        # Step 4: Prepare sources
        sources = []
        for article in articles:
            sources.append({
                "id": article.id,
                "title": article.title,
                "url": article.url,
                "source": article.source,
                "published_at": str(article.published_at) if article.published_at else None,
                "language": article.detected_language or article.language,
                "sentiment": article.sentiment_label,
                "is_goi": article.is_goi
            })

        logger.info(f"[LIGHTWEIGHT RAG] Generated answer, tokens: {result['tokens_used']}, cost: ${result['cost_estimate']:.4f}")

        return QueryResponse(
            answer=result["answer"],
            sources=sources,
            api_tokens_used=result["tokens_used"],
            cost_estimate=result["cost_estimate"]
        )

    except Exception as e:
        logger.error(f"[LIGHTWEIGHT RAG ERROR] {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"RAG query failed: {str(e)}")


@router.get("/status")
async def get_rag_status():
    """Get lightweight RAG system status"""
    api_key_configured = bool(settings.OPENAI_API_KEY or os.getenv("OPENAI_API_KEY"))

    return {
        "system": "lightweight_rag",
        "openai_configured": api_key_configured,
        "model": "gpt-3.5-turbo",
        "optimization": "low_cost",
        "status": "ready" if api_key_configured else "needs_api_key",
        "initialized": True  # Always initialized for lightweight RAG
    }


@router.post("/build")
async def build_vector_store(
    request: dict = None
):
    """Build vector store (dummy for lightweight RAG - no actual vector store)"""
    # For lightweight RAG, there's no vector store to build
    # Just return success
    return {
        "status": "completed",
        "message": "Lightweight RAG is always ready - no vector store needed"
    }


@router.get("/quick-insights")
async def get_quick_insights(
    days: int = 7
):
    """Get quick insights for the last N days"""
    try:
        db = get_database()
        session = db.get_session()

        # Calculate cutoff date
        cutoff_date = datetime.utcnow() - timedelta(days=days)

        # Get articles from last N days
        articles = session.query(Article).filter(
            Article.published_at >= cutoff_date
        ).all()

        # Calculate insights
        top_topics = {}
        sentiment_distribution = {}
        top_ministries = {}

        for article in articles:
            # Simple topic extraction from title (basic keyword counting)
            if article.title:
                words = article.title.lower().split()
                for word in words:
                    if len(word) > 3:  # Skip short words
                        top_topics[word] = top_topics.get(word, 0) + 1

            # Sentiment distribution
            sentiment = article.sentiment_label or 'neutral'
            sentiment_distribution[sentiment] = sentiment_distribution.get(sentiment, 0) + 1

            # Ministries
            if article.goi_ministries:
                for ministry in article.goi_ministries:
                    top_ministries[ministry] = top_ministries.get(ministry, 0) + 1

        # Sort and limit
        top_topics_sorted = sorted(top_topics.items(), key=lambda x: x[1], reverse=True)[:10]
        top_ministries_sorted = sorted(top_ministries.items(), key=lambda x: x[1], reverse=True)[:10]

        return {
            "top_topics": top_topics_sorted,
            "sentiment_distribution": sentiment_distribution,
            "top_ministries": top_ministries_sorted,
            "total_articles": len(articles),
            "days": days
        }

    except Exception as e:
        logger.error(f"Failed to get quick insights: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get insights: {str(e)}")


@router.get("/suggestions")
async def get_query_suggestions(
    language: str = "en"
):
    """Get suggested questions for the lightweight RAG assistant"""
    suggestions = {
        "en": [
            "Summarize today's news about the Prime Minister",
            "What are the latest government schemes announced?",
            "Show me positive news about Jal Jeevan Mission",
            "What did the Finance Minister say recently?",
            "Summarize news about digital India initiatives",
            "What are the trending topics in government news?",
            "Show me news about healthcare schemes",
            "What's happening with railway modernization?"
        ],
        "hi": [
            "प्रधानमंत्री के बारे में आज की खबरों का सारांश दें",
            "हाल ही में घोषित सरकारी योजनाएं क्या हैं?",
            "जल जीवन मिशन के बारे में सकारात्मक समाचार दिखाएं",
            "वित्त मंत्री ने हाल ही में क्या कहा?",
            "डिजिटल इंडिया पहल के बारे में समाचारों का सारांश दें",
            "सरकारी समाचारों में ट्रेंडिंग विषय क्या हैं?",
            "स्वास्थ्य योजनाओं के बारे में समाचार दिखाएं",
            "रेलवे आधुनिकीकरण के साथ क्या हो रहा है?"
        ]
    }

    return {
        "suggestions": suggestions.get(language, suggestions["en"]),
        "language": language
    }
