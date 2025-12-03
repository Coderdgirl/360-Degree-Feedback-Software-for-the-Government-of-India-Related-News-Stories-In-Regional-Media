"""
RAG (Retrieval-Augmented Generation) Assistant for NewsScope India
Provides intelligent Q&A over multilingual government news articles
"""
from __future__ import annotations
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
import json
import os
import hashlib

from sqlalchemy import and_, or_, desc, func
from sqlalchemy.orm import Session
import numpy as np

# LangChain imports
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_core.prompts import PromptTemplate
from langchain_community.llms import HuggingFacePipeline

# Optional: OpenAI (if API key provided)
try:
    from langchain_openai import OpenAIEmbeddings, ChatOpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

from .database import Article, get_database
from .config import settings
from .language_processor import MultilingualProcessor


class RAGAssistant:
    """
    Multilingual RAG Assistant for Government News Q&A
    """
    
    def __init__(
        self,
        db: Session,
        embedding_model: str = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        use_openai: bool = False,
        cache_dir: str = "./vector_cache"
    ):
        """
        Initialize RAG Assistant
        
        Args:
            db: Database session
            embedding_model: HuggingFace model for embeddings
            use_openai: Use OpenAI embeddings/LLM if available
            cache_dir: Directory to cache vector stores
        """
        self.db = db
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
        
        # Initialize translation service for multilingual support
        self.translator = MultilingualProcessor()
        
        # Initialize embeddings
        if use_openai and OPENAI_AVAILABLE and os.getenv("OPENAI_API_KEY"):
            self.embeddings = OpenAIEmbeddings()
            self.use_openai = True
        else:
            self.embeddings = HuggingFaceEmbeddings(
                model_name=embedding_model,
                model_kwargs={'device': 'cpu'},
                encode_kwargs={'normalize_embeddings': True}
            )
            self.use_openai = False
        
        # Text splitter for chunking
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
        
        # Vector store (lazy loaded)
        self.vectorstore: Optional[FAISS] = None
        self.last_update: Optional[datetime] = None
        
    def _prepare_documents(
        self,
        articles: List[Article],
        include_english: bool = True
    ) -> List[Document]:
        """
        Convert articles to LangChain Documents with metadata
        
        Args:
            articles: List of Article objects
            include_english: Include English translations
            
        Returns:
            List of Document objects
        """
        documents = []
        
        for article in articles:
            # Original language content
            content_parts = []
            if article.title:
                content_parts.append(f"Title: {article.title}")
            if article.summary:
                content_parts.append(f"Summary: {article.summary}")
            if article.content and len(article.content) > 100:
                content_parts.append(f"Content: {article.content[:2000]}")  # Limit content length
            
            original_text = "\n\n".join(content_parts)
            
            if not original_text.strip():
                continue
                
            # Metadata for filtering and source tracking
            metadata = {
                "article_id": article.id,
                "url": article.url,
                "source": article.source or "Unknown",
                "language": article.detected_language or article.language or "unknown",
                "region": article.region or "India",
                "published_at": str(article.published_at) if article.published_at else None,
                "sentiment": article.sentiment_label or "neutral",
                "sentiment_score": article.sentiment_score or 0.0,
                "is_goi": article.is_goi or False,
                "ministries": article.goi_ministries or [],
                "schemes": article.goi_schemes or [],
                "topics": article.topic_labels or [],
            }
            
            # Add original language document
            doc = Document(
                page_content=original_text,
                metadata={**metadata, "content_type": "original"}
            )
            documents.append(doc)
            
            # Add English translation if available and requested
            if include_english and (article.translated_title or article.translated_summary):
                english_parts = []
                if article.translated_title:
                    english_parts.append(f"Title: {article.translated_title}")
                if article.translated_summary:
                    english_parts.append(f"Summary: {article.translated_summary}")
                
                english_text = "\n\n".join(english_parts)
                if english_text.strip():
                    eng_doc = Document(
                        page_content=english_text,
                        metadata={**metadata, "content_type": "english_translation"}
                    )
                    documents.append(eng_doc)
        
        return documents
    
    def build_vectorstore(
        self,
        days: int = 30,
        filters: Optional[Dict[str, Any]] = None,
        force_rebuild: bool = False
    ) -> FAISS:
        """
        Build or update the vector store from recent articles
        
        Args:
            days: Number of days of articles to include
            filters: Additional filters (language, region, is_goi, etc.)
            force_rebuild: Force rebuild even if cache exists
            
        Returns:
            FAISS vector store
        """
        # Check cache
        cache_key = self._get_cache_key(days, filters)
        cache_path = os.path.join(self.cache_dir, cache_key)
        
        if not force_rebuild and os.path.exists(cache_path):
            try:
                self.vectorstore = FAISS.load_local(cache_path, self.embeddings)
                print(f"Loaded vector store from cache: {cache_path}")
                return self.vectorstore
            except Exception as e:
                print(f"Failed to load cache: {e}, rebuilding...")
        
        # Query articles
        query = self.db.query(Article)
        
        # Date filter
        if days:
            cutoff_date = datetime.utcnow() - timedelta(days=days)
            query = query.filter(Article.published_at >= cutoff_date)
        
        # Additional filters
        if filters:
            if filters.get("language"):
                query = query.filter(Article.detected_language == filters["language"])
            if filters.get("region"):
                query = query.filter(Article.region == filters["region"])
            if filters.get("is_goi") is not None:
                query = query.filter(Article.is_goi == filters["is_goi"])
            if filters.get("sentiment"):
                query = query.filter(Article.sentiment_label == filters["sentiment"])
            if filters.get("ministries"):
                query = query.filter(Article.goi_ministries.contains(filters["ministries"]))
        
        # Execute query
        articles = query.order_by(desc(Article.published_at)).limit(5000).all()
        
        if not articles:
            raise ValueError("No articles found matching the criteria")
        
        print(f"Building vector store from {len(articles)} articles...")
        
        # Prepare documents
        documents = self._prepare_documents(articles)
        print(f"Prepared {len(documents)} document chunks")
        
        # Split into smaller chunks
        split_docs = self.text_splitter.split_documents(documents)
        print(f"Split into {len(split_docs)} smaller chunks")
        
        # Build vector store
        self.vectorstore = FAISS.from_documents(split_docs, self.embeddings)
        
        # Save to cache
        try:
            self.vectorstore.save_local(cache_path)
            print(f"Saved vector store to cache: {cache_path}")
        except Exception as e:
            print(f"Failed to save cache: {e}")
        
        self.last_update = datetime.utcnow()
        return self.vectorstore
    
    def _get_cache_key(self, days: int, filters: Optional[Dict[str, Any]]) -> str:
        """Generate cache key based on parameters"""
        filter_str = json.dumps(filters or {}, sort_keys=True)
        key_str = f"days_{days}_filters_{filter_str}"
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def _create_prompt_template(self, language: str = "en") -> PromptTemplate:
        """
        Create language-specific prompt template
        
        Args:
            language: Target language code
            
        Returns:
            PromptTemplate
        """
        if language == "hi":
            template = """
            आप भारत सरकार की खबरों के लिए एक सहायक AI हैं। दिए गए संदर्भ के आधार पर प्रश्न का उत्तर दें।
            
            संदर्भ:
            {context}
            
            प्रश्न: {question}
            
            उत्तर (संक्षिप्त और सटीक):
            """
        else:
            template = """
            You are an AI assistant specialized in Government of India news. Answer the question based on the provided context.
            
            Context:
            {context}
            
            Question: {question}
            
            Answer (concise and accurate):
            """
        
        return PromptTemplate(
            template=template,
            input_variables=["context", "question"]
        )
    
    def query(
        self,
        question: str,
        k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        language: str = "en"
    ) -> Dict[str, Any]:
        """
        Query the RAG system
        
        Args:
            question: User question
            k: Number of documents to retrieve
            filters: Metadata filters
            language: Response language
            
        Returns:
            Dict with answer and sources
        """
        if not self.vectorstore:
            raise ValueError("Vector store not initialized. Call build_vectorstore() first.")
        
        # Translate question to English if needed (for better retrieval)
        question_en = question
        if language != "en":
            try:
                # Use translate_to_english method
                question_en = self.translator.translate_to_english(question, language) or question
            except:
                pass  # Use original if translation fails
        
        # Retrieve relevant documents
        if filters:
            # FAISS doesn't support metadata filtering directly, so we retrieve more and filter
            docs = self.vectorstore.similarity_search(question_en, k=k*3)
            docs = self._filter_docs_by_metadata(docs, filters)[:k]
        else:
            docs = self.vectorstore.similarity_search(question_en, k=k)
        
        if not docs:
            return {
                "answer": "I couldn't find any relevant information to answer your question.",
                "sources": [],
                "confidence": 0.0
            }
        
        # Build context from retrieved docs
        context = "\n\n---\n\n".join([
            f"[Source {i+1}] ({doc.metadata.get('source', 'Unknown')})\n{doc.page_content}"
            for i, doc in enumerate(docs)
        ])
        
        # Generate answer using simple summarization
        # For production, integrate with an LLM (OpenAI, Hugging Face, etc.)
        answer = self._generate_answer(context, question, docs, language)
        
        # Extract sources
        sources = []
        seen_urls = set()
        for doc in docs:
            url = doc.metadata.get("url")
            if url and url not in seen_urls:
                seen_urls.add(url)
                sources.append({
                    "article_id": doc.metadata.get("article_id"),
                    "url": url,
                    "source": doc.metadata.get("source"),
                    "published_at": doc.metadata.get("published_at"),
                    "language": doc.metadata.get("language"),
                    "sentiment": doc.metadata.get("sentiment"),
                    "ministries": doc.metadata.get("ministries", []),
                    "schemes": doc.metadata.get("schemes", []),
                })
        
        return {
            "answer": answer,
            "sources": sources[:10],  # Limit sources
            "confidence": self._calculate_confidence(docs),
            "retrieved_docs": len(docs)
        }
    
    def _filter_docs_by_metadata(
        self,
        docs: List[Document],
        filters: Dict[str, Any]
    ) -> List[Document]:
        """Filter documents by metadata"""
        filtered = []
        for doc in docs:
            match = True
            for key, value in filters.items():
                if key == "ministries" and isinstance(value, list):
                    # Check if any ministry matches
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
    
    def _generate_answer(
        self,
        context: str,
        question: str,
        docs: List[Document],
        language: str
    ) -> str:
        """
        Generate answer from context (simplified version)
        For production: integrate with OpenAI/Claude/Llama
        """
        # Simple extractive summarization
        # In production, use an LLM for better answers
        
        if self.use_openai and OPENAI_AVAILABLE:
            try:
                llm = ChatOpenAI(temperature=0.3, model="gpt-3.5-turbo")
                prompt = self._create_prompt_template(language)
                response = llm.predict(prompt.format(context=context[:4000], question=question))
                return response
            except Exception as e:
                print(f"OpenAI error: {e}, falling back to extractive")
        
        # Fallback: extractive summary
        sentences = []
        for doc in docs[:3]:  # Top 3 docs
            content = doc.page_content
            # Extract key sentences
            parts = content.split("\n")
            for part in parts:
                if len(part) > 50 and (":" in part or "?" in part or "।" in part):
                    sentences.append(part.strip())
        
        answer = " ".join(sentences[:3])  # First 3 sentences
        
        # Translation from English to other languages not yet implemented
        # Answer will be in English for now
        # TODO: Add English-to-Indian-language translation
        
        return answer or "Based on the available information, I found relevant articles but couldn't generate a specific answer."
    
    def _calculate_confidence(self, docs: List[Document]) -> float:
        """Calculate confidence score based on retrieved documents"""
        if not docs:
            return 0.0
        
        # Simple heuristic: more docs + metadata richness = higher confidence
        score = min(len(docs) / 5.0, 1.0)  # More docs = higher confidence
        
        # Boost if docs have rich metadata
        for doc in docs:
            if doc.metadata.get("ministries") or doc.metadata.get("schemes"):
                score += 0.05
        
        return min(score, 1.0)
    
    def get_summary(
        self,
        filters: Dict[str, Any],
        summary_type: str = "topics"
    ) -> Dict[str, Any]:
        """
        Get aggregated summary based on filters
        
        Args:
            filters: Filters (date range, language, sentiment, etc.)
            summary_type: "topics", "sentiment", "ministries", etc.
            
        Returns:
            Summary statistics
        """
        query = self.db.query(Article)
        
        # Apply filters
        if filters.get("date_from"):
            query = query.filter(Article.published_at >= filters["date_from"])
        if filters.get("date_to"):
            query = query.filter(Article.published_at <= filters["date_to"])
        if filters.get("language"):
            query = query.filter(Article.detected_language == filters["language"])
        if filters.get("sentiment"):
            query = query.filter(Article.sentiment_label == filters["sentiment"])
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
        
        else:
            return {
                "total_articles": len(articles),
                "date_range": {
                    "from": str(min(a.published_at for a in articles if a.published_at)) if articles else None,
                    "to": str(max(a.published_at for a in articles if a.published_at)) if articles else None
                }
            }


# Helper function to get RAG instance
_rag_instance: Optional[RAGAssistant] = None

def get_rag_assistant(db: Session) -> RAGAssistant:
    """Get or create RAG assistant singleton"""
    global _rag_instance
    if _rag_instance is None:
        _rag_instance = RAGAssistant(db)
    return _rag_instance
