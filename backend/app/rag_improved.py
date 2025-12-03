"""
IMPROVED RAG Assistant with Better Summarization
Replaces GPT-4 with open-source alternatives:
- BART/T5 for summarization
- Sentence-BERT for embeddings
- Extractive + Abstractive summarization
"""
from __future__ import annotations
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import os
import hashlib
import json

from sqlalchemy.orm import Session
from sqlalchemy import desc
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings

from .database import Article
from .language_processor import MultilingualProcessor

# Summarization models
try:
    from transformers import pipeline
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False


class ImprovedRAGAssistant:
    """Enhanced RAG with better summarization (no GPT-4 needed)"""
    
    def __init__(
        self,
        db: Session,
        cache_dir: str = "./vector_cache"
    ):
        self.db = db
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
        
        # Multilingual embeddings (better than OpenAI for Indian languages)
        self.embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
            model_kwargs={'device': 'cpu'},
            encode_kwargs={'normalize_embeddings': True}
        )
        
        # Summarization pipeline (lazy loaded)
        self._summarizer = None
        
        # Translation
        self.translator = MultilingualProcessor()
        
        # Text splitter
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
        
        self.vectorstore: Optional[FAISS] = None
        self.last_update: Optional[datetime] = None
    
    @property
    def summarizer(self):
        """Lazy load summarization model"""
        if self._summarizer is None and TRANSFORMERS_AVAILABLE:
            try:
                # Use BART for English summarization (better than GPT-3.5 for this task)
                self._summarizer = pipeline(
                    "summarization",
                    model="facebook/bart-large-cnn",
                    device=-1  # CPU
                )
            except:
                # Fallback to smaller model
                try:
                    self._summarizer = pipeline(
                        "summarization",
                        model="sshleifer/distilbart-cnn-12-6",
                        device=-1
                    )
                except:
                    self._summarizer = False
        return self._summarizer if self._summarizer is not False else None
    
    def build_vectorstore(
        self,
        days: int = 30,
        filters: Optional[Dict[str, Any]] = None,
        force_rebuild: bool = False
    ) -> FAISS:
        """Build vector store from articles"""
        cache_key = self._get_cache_key(days, filters)
        cache_path = os.path.join(self.cache_dir, cache_key)
        
        if not force_rebuild and os.path.exists(cache_path):
            try:
                self.vectorstore = FAISS.load_local(cache_path, self.embeddings, allow_dangerous_deserialization=True)
                return self.vectorstore
            except:
                pass
        
        # Query articles
        query = self.db.query(Article)
        
        if days:
            cutoff = datetime.utcnow() - timedelta(days=days)
            query = query.filter(Article.published_at >= cutoff)
        
        if filters:
            if filters.get("language"):
                query = query.filter(Article.detected_language == filters["language"])
            if filters.get("is_goi") is not None:
                query = query.filter(Article.is_goi == filters["is_goi"])
            if filters.get("sentiment"):
                query = query.filter(Article.sentiment_label == filters["sentiment"])
        
        articles = query.order_by(desc(Article.published_at)).limit(5000).all()
        
        if not articles:
            raise ValueError("No articles found")
        
        # Prepare documents
        documents = self._prepare_documents(articles)
        split_docs = self.text_splitter.split_documents(documents)
        
        # Build vector store
        self.vectorstore = FAISS.from_documents(split_docs, self.embeddings)
        
        # Cache
        try:
            self.vectorstore.save_local(cache_path)
        except:
            pass
        
        self.last_update = datetime.utcnow()
        return self.vectorstore
    
    def _prepare_documents(self, articles: List[Article]) -> List[Document]:
        """Convert articles to documents"""
        documents = []
        
        for article in articles:
            # Use English translation if available, otherwise original
            title = article.translated_title or article.title
            summary = article.translated_summary or article.summary
            
            if not title and not summary:
                continue
            
            content = f"Title: {title}\n\nSummary: {summary}"
            
            metadata = {
                "article_id": article.id,
                "url": article.url,
                "source": article.source or "Unknown",
                "language": article.detected_language or "unknown",
                "published_at": str(article.published_at) if article.published_at else None,
                "sentiment": article.sentiment_label or "neutral",
                "is_goi": article.is_goi or False,
                "ministries": article.goi_ministries or [],
                "schemes": article.goi_schemes or [],
            }
            
            documents.append(Document(page_content=content, metadata=metadata))
        
        return documents
    
    def query(
        self,
        question: str,
        k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        language: str = "en"
    ) -> Dict[str, Any]:
        """Query RAG system with improved summarization"""
        if not self.vectorstore:
            raise ValueError("Vector store not initialized")
        
        # Translate question to English if needed
        question_en = question
        if language != "en":
            try:
                question_en = self.translator.translate_to_english(question, language) or question
            except:
                pass
        
        # Retrieve documents
        docs = self.vectorstore.similarity_search(question_en, k=k*2)
        
        if filters:
            docs = self._filter_docs(docs, filters)
        
        docs = docs[:k]
        
        if not docs:
            return {
                "answer": "No relevant information found.",
                "sources": [],
                "confidence": 0.0,
                "retrieved_docs": 0
            }
        
        # Generate answer with improved summarization
        answer = self._generate_improved_answer(docs, question_en, language)
        
        # Extract sources
        sources = []
        seen = set()
        for doc in docs:
            url = doc.metadata.get("url")
            if url and url not in seen:
                seen.add(url)
                sources.append({
                    "article_id": doc.metadata.get("article_id"),
                    "url": url,
                    "source": doc.metadata.get("source"),
                    "published_at": doc.metadata.get("published_at"),
                    "sentiment": doc.metadata.get("sentiment"),
                    "ministries": doc.metadata.get("ministries", []),
                })
        
        return {
            "answer": answer,
            "sources": sources[:10],
            "confidence": min(len(docs) / k, 1.0),
            "retrieved_docs": len(docs)
        }
    
    def _generate_improved_answer(
        self,
        docs: List[Document],
        question: str,
        language: str
    ) -> str:
        """Generate answer using BART/T5 summarization"""
        
        # Combine relevant content
        combined_text = "\n\n".join([doc.page_content for doc in docs[:3]])
        
        # Limit length
        if len(combined_text) > 3000:
            combined_text = combined_text[:3000]
        
        # Try abstractive summarization with BART
        if self.summarizer:
            try:
                # Add question context
                input_text = f"Question: {question}\n\nContext: {combined_text}"
                
                summary = self.summarizer(
                    input_text,
                    max_length=200,
                    min_length=50,
                    do_sample=False,
                    truncation=True
                )[0]['summary_text']
                
                return summary
            except:
                pass
        
        # Fallback: Extractive summarization
        return self._extractive_summary(docs, question)
    
    def _extractive_summary(self, docs: List[Document], question: str) -> str:
        """Extractive summarization fallback"""
        sentences = []
        question_words = set(question.lower().split())
        
        for doc in docs[:3]:
            for line in doc.page_content.split("\n"):
                if len(line) > 50:
                    # Score by question word overlap
                    line_words = set(line.lower().split())
                    overlap = len(question_words & line_words)
                    if overlap > 0:
                        sentences.append((overlap, line.strip()))
        
        # Sort by relevance
        sentences.sort(reverse=True, key=lambda x: x[0])
        
        # Take top 3 sentences
        result = " ".join([s[1] for s in sentences[:3]])
        
        return result or "Based on the retrieved articles, relevant information is available in the sources."
    
    def _filter_docs(self, docs: List[Document], filters: Dict[str, Any]) -> List[Document]:
        """Filter documents by metadata"""
        filtered = []
        for doc in docs:
            match = True
            for key, value in filters.items():
                if key == "ministries" and isinstance(value, list):
                    doc_ministries = doc.metadata.get("ministries", [])
                    if not any(m in doc_ministries for m in value):
                        match = False
                        break
                elif doc.metadata.get(key) != value:
                    match = False
                    break
            if match:
                filtered.append(doc)
        return filtered
    
    def _get_cache_key(self, days: int, filters: Optional[Dict[str, Any]]) -> str:
        """Generate cache key"""
        filter_str = json.dumps(filters or {}, sort_keys=True)
        key_str = f"days_{days}_filters_{filter_str}"
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def get_summary(
        self,
        filters: Dict[str, Any],
        summary_type: str = "topics"
    ) -> Dict[str, Any]:
        """Get aggregated summary"""
        query = self.db.query(Article)
        
        if filters.get("date_from"):
            query = query.filter(Article.published_at >= filters["date_from"])
        if filters.get("date_to"):
            query = query.filter(Article.published_at <= filters["date_to"])
        if filters.get("language"):
            query = query.filter(Article.detected_language == filters["language"])
        if filters.get("is_goi") is not None:
            query = query.filter(Article.is_goi == filters["is_goi"])
        
        articles = query.all()
        
        if summary_type == "topics":
            topic_counts = {}
            for article in articles:
                for topic in (article.topic_labels or []):
                    topic_counts[topic] = topic_counts.get(topic, 0) + 1
            return {"topics": sorted(topic_counts.items(), key=lambda x: x[1], reverse=True)[:10]}
        
        elif summary_type == "sentiment":
            sentiment_counts = {}
            for article in articles:
                sent = article.sentiment_label or "neutral"
                sentiment_counts[sent] = sentiment_counts.get(sent, 0) + 1
            return {"sentiment_distribution": sentiment_counts}
        
        elif summary_type == "ministries":
            ministry_counts = {}
            for article in articles:
                for ministry in (article.goi_ministries or []):
                    ministry_counts[ministry] = ministry_counts.get(ministry, 0) + 1
            return {"ministries": sorted(ministry_counts.items(), key=lambda x: x[1], reverse=True)[:15]}
        
        return {"total_articles": len(articles)}


# Singleton
_rag_instance: Optional[ImprovedRAGAssistant] = None

def get_improved_rag(db: Session) -> ImprovedRAGAssistant:
    """Get improved RAG instance"""
    global _rag_instance
    if _rag_instance is None:
        _rag_instance = ImprovedRAGAssistant(db)
        # Try to load cached vectorstore on initialization
        try:
            _rag_instance.build_vectorstore(days=30, force_rebuild=False)
        except Exception as e:
            print(f"Note: Vector store not yet built: {e}")
    return _rag_instance
