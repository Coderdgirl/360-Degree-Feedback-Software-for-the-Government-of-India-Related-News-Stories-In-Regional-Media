import React, { useState, useRef, useEffect } from 'react';
import { Send, Loader2, Sparkles, BookOpen, TrendingUp, History, Trash2, Download, Plus, MessageSquare, Clock } from 'lucide-react';

interface Message {
  id: string;
  type: 'user' | 'assistant';
  content: string;
  sources?: Source[];
  confidence?: number;
  timestamp: Date;
}

interface ChatSession {
  id: string;
  title: string;
  messages: Message[];
  createdAt: Date;
  updatedAt: Date;
}

interface Source {
  id: string;
  title: string;
  url: string;
  source: string;
  published_at?: string;
  language: string;
  sentiment?: string;
  is_goi?: boolean;
}

interface RAGAssistantProps {
  apiBaseUrl?: string;
  language?: string;
}

const RAGAssistant: React.FC<RAGAssistantProps> = ({ 
  apiBaseUrl = '/api',
  language = 'en'
}) => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [quickInsights, setQuickInsights] = useState<any>(null);
  const [ragStatus, setRagStatus] = useState<any>(null);
  const [chatSessions, setChatSessions] = useState<ChatSession[]>([]);
  const [currentSessionId, setCurrentSessionId] = useState<string | null>(null);
  const [showHistory, setShowHistory] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  useEffect(() => {
    loadSuggestions();
    loadQuickInsights();
    checkRagStatus();
    loadChatSessions();
  }, [language]);

  useEffect(() => {
    saveChatSessions();
  }, [chatSessions]);

  const checkRagStatus = async () => {
    try {
      const token = localStorage.getItem('token');
      const response = await fetch(`${apiBaseUrl}/rag/status`, {
        headers: { 
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });
      const data = await response.json();
      setRagStatus(data);
      
      // Auto-build if not initialized
      if (data && !data.initialized) {
        await buildVectorStore();
      }
    } catch (error) {
      console.error('Failed to check RAG status:', error);
      setRagStatus({ initialized: false, error: true });
    }
  };

  const buildVectorStore = async () => {
    try {
      const token = localStorage.getItem('token');
      await fetch(`${apiBaseUrl}/rag/build`, {
        method: 'POST',
        headers: { 
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          days: 30,
          force_rebuild: false
        })
      });
    } catch (error) {
      console.error('Failed to build vector store:', error);
    }
  };

  const loadSuggestions = async () => {
    try {
      const token = localStorage.getItem('token');
      const response = await fetch(`${apiBaseUrl}/rag/suggestions?language=${language}`, {
        headers: { 
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });
      const data = await response.json();
      setSuggestions(data?.suggestions || []);
    } catch (error) {
      console.error('Failed to load suggestions:', error);
      setSuggestions([]);
    }
  };

  const loadQuickInsights = async () => {
    try {
      const token = localStorage.getItem('token');
      const response = await fetch(`${apiBaseUrl}/rag/quick-insights?days=7`, {
        headers: { 
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });
      const data = await response.json();
      setQuickInsights(data);
    } catch (error) {
      console.error('Failed to load quick insights:', error);
      setQuickInsights(null);
    }
  };

  const sendQuery = async (question: string) => {
    if (!question.trim()) return;

    console.log('[RAG Assistant] Sending query:', question);

    // Add user message
    const userMessage: Message = {
      id: `user-${Date.now()}`,
      type: 'user',
      content: question,
      timestamp: new Date()
    };
    const newMessages = [...messages, userMessage];
    setMessages(newMessages);
    updateCurrentSession(newMessages);
    setInputValue('');
    setIsLoading(true);

    try {
      const token = localStorage.getItem('token');
      const url = `${apiBaseUrl}/rag/query`;
      console.log('[RAG Assistant] Calling API:', url);

      const response = await fetch(url, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          question,
          language,
          k: 5
        })
      });

      console.log('[RAG Assistant] Response status:', response.status);

      if (!response.ok) {
        const errorText = await response.text();
        console.error('[RAG Assistant] API error:', errorText);
        throw new Error(`API returned ${response.status}: ${errorText}`);
      }

      const data = await response.json();
      console.log('[RAG Assistant] Response data:', data);

      // Add assistant response
      const assistantMessage: Message = {
        id: `assistant-${Date.now()}`,
        type: 'assistant',
        content: data?.answer || 'No response received.',
        sources: data?.sources || [],
        confidence: data?.confidence,
        timestamp: new Date()
      };
      const updatedMessages = [...newMessages, assistantMessage];
      setMessages(updatedMessages);
      updateCurrentSession(updatedMessages);
    } catch (error: any) {
      console.error('[RAG Assistant] Error:', error);
      // Add error message
      const errorMessage: Message = {
        id: `error-${Date.now()}`,
        type: 'assistant',
        content: `Error: ${error.message || 'Sorry, I encountered an error processing your question.'}`,
        timestamp: new Date()
      };
      const errorMessages = [...newMessages, errorMessage];
      setMessages(errorMessages);
      updateCurrentSession(errorMessages);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    sendQuery(inputValue);
  };

  const handleSuggestionClick = (suggestion: string) => {
    sendQuery(suggestion);
  };

  const loadChatSessions = () => {
    const saved = localStorage.getItem('rag_chat_sessions');
    if (saved) {
      try {
        const sessions = JSON.parse(saved).map((s: any) => ({
          ...s,
          createdAt: new Date(s.createdAt),
          updatedAt: new Date(s.updatedAt),
          messages: s.messages.map((m: any) => ({ ...m, timestamp: new Date(m.timestamp) }))
        }));
        setChatSessions(sessions);
      } catch (e) {
        console.error('Failed to load chat sessions:', e);
      }
    }
  };

  const saveChatSessions = () => {
    localStorage.setItem('rag_chat_sessions', JSON.stringify(chatSessions));
  };

  const createNewSession = () => {
    const newSession: ChatSession = {
      id: `session-${Date.now()}`,
      title: `Chat ${chatSessions.length + 1}`,
      messages: [],
      createdAt: new Date(),
      updatedAt: new Date()
    };
    setChatSessions(prev => [newSession, ...prev]);
    setCurrentSessionId(newSession.id);
    setMessages([]);
    setShowHistory(false);
  };

  const loadSession = (sessionId: string) => {
    const session = chatSessions.find(s => s.id === sessionId);
    if (session) {
      setMessages(session.messages);
      setCurrentSessionId(sessionId);
      setShowHistory(false);
    }
  };

  const deleteSession = (sessionId: string) => {
    setChatSessions(prev => prev.filter(s => s.id !== sessionId));
    if (currentSessionId === sessionId) {
      setMessages([]);
      setCurrentSessionId(null);
    }
  };

  const updateCurrentSession = (newMessages: Message[]) => {
    if (!currentSessionId) {
      // Create new session if none exists
      const newSession: ChatSession = {
        id: `session-${Date.now()}`,
        title: newMessages[0]?.content.slice(0, 50) || 'New Chat',
        messages: newMessages,
        createdAt: new Date(),
        updatedAt: new Date()
      };
      setChatSessions(prev => [newSession, ...prev]);
      setCurrentSessionId(newSession.id);
    } else {
      setChatSessions(prev => prev.map(session => 
        session.id === currentSessionId
          ? { 
              ...session, 
              messages: newMessages,
              updatedAt: new Date(),
              title: session.title === `Chat ${chatSessions.length}` && newMessages.length > 0
                ? newMessages[0].content.slice(0, 50)
                : session.title
            }
          : session
      ));
    }
  };

  const exportChat = () => {
    const session = chatSessions.find(s => s.id === currentSessionId);
    if (!session) return;

    const content = session.messages.map(m => 
      `[${m.timestamp.toLocaleString()}] ${m.type.toUpperCase()}: ${m.content}`
    ).join('\n\n');

    const blob = new Blob([content], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `chat-${session.title.replace(/[^a-z0-9]/gi, '-')}-${Date.now()}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const clearCurrentChat = () => {
    if (confirm('Clear current chat?')) {
      setMessages([]);
      setCurrentSessionId(null);
    }
  };

  return (
    <div className="flex h-full bg-gray-50">
      {/* Sidebar - Chat History */}
      {showHistory && (
        <div className="w-80 bg-white border-r border-gray-200 flex flex-col">
          <div className="p-4 border-b border-gray-200">
            <div className="flex items-center justify-between mb-3">
              <h3 className="font-semibold text-gray-900 flex items-center">
                <History className="w-4 h-4 mr-2" />
                {language === 'hi' ? 'चैट इतिहास' : 'Chat History'}
              </h3>
              <button
                onClick={() => setShowHistory(false)}
                className="text-gray-400 hover:text-gray-600"
              >
                ✕
              </button>
            </div>
            <button
              onClick={createNewSession}
              className="w-full flex items-center justify-center space-x-2 px-3 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors"
            >
              <Plus className="w-4 h-4" />
              <span className="text-sm">{language === 'hi' ? 'नई चैट' : 'New Chat'}</span>
            </button>
          </div>
          
          <div className="flex-1 overflow-y-auto p-2">
            {chatSessions.length === 0 ? (
              <div className="text-center py-8 text-gray-500 text-sm">
                {language === 'hi' ? 'कोई चैट इतिहास नहीं' : 'No chat history'}
              </div>
            ) : (
              <div className="space-y-1">
                {chatSessions.map(session => (
                  <div
                    key={session.id}
                    className={`p-3 rounded-lg cursor-pointer transition-colors ${
                      currentSessionId === session.id
                        ? 'bg-indigo-50 border border-indigo-200'
                        : 'hover:bg-gray-50 border border-transparent'
                    }`}
                  >
                    <div className="flex items-start justify-between" onClick={() => loadSession(session.id)}>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center space-x-2 mb-1">
                          <MessageSquare className="w-3 h-3 text-gray-400 flex-shrink-0" />
                          <p className="text-sm font-medium text-gray-900 truncate">
                            {session.title}
                          </p>
                        </div>
                        <div className="flex items-center space-x-2 text-xs text-gray-500">
                          <Clock className="w-3 h-3" />
                          <span>{session.updatedAt.toLocaleDateString()}</span>
                          <span>•</span>
                          <span>{session.messages.length} msgs</span>
                        </div>
                      </div>
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          deleteSession(session.id);
                        }}
                        className="ml-2 text-gray-400 hover:text-red-600 transition-colors"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col">
        {/* Header */}
        <div className="bg-white border-b border-gray-200 p-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <button
                onClick={() => setShowHistory(!showHistory)}
                className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
                title={language === 'hi' ? 'चैट इतिहास' : 'Chat History'}
              >
                <History className="w-5 h-5 text-gray-600" />
              </button>
              <Sparkles className="w-6 h-6 text-indigo-600" />
              <div>
                <h2 className="text-xl font-semibold text-gray-900">
                  {language === 'hi' ? 'समाचार सहायक' : 'News Assistant'}
                </h2>
                <p className="text-sm text-gray-500">
                  {language === 'hi' 
                    ? 'सरकारी समाचारों के बारे में प्रश्न पूछें' 
                    : 'Ask questions about government news'}
                </p>
              </div>
            </div>
            
            <div className="flex items-center space-x-2">
              {messages.length > 0 && (
                <>
                  <button
                    onClick={exportChat}
                    className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
                    title={language === 'hi' ? 'चैट निर्यात करें' : 'Export Chat'}
                  >
                    <Download className="w-5 h-5 text-gray-600" />
                  </button>
                  <button
                    onClick={clearCurrentChat}
                    className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
                    title={language === 'hi' ? 'चैट साफ़ करें' : 'Clear Chat'}
                  >
                    <Trash2 className="w-5 h-5 text-gray-600" />
                  </button>
                </>
              )}
              {ragStatus && (
                <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                  ragStatus.initialized ? 'bg-green-100 text-green-800' : 'bg-yellow-100 text-yellow-800'
                }`}>
                  {ragStatus.initialized ? '● Ready' : '● Building...'}
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Quick Insights */}
        {quickInsights && messages.length === 0 && (
        <div className="bg-white border-b border-gray-200 p-4">
          <h3 className="text-sm font-medium text-gray-900 mb-3 flex items-center">
            <TrendingUp className="w-4 h-4 mr-2 text-indigo-600" />
            {language === 'hi' ? 'त्वरित अंतर्दृष्टि (पिछले 7 दिन)' : 'Quick Insights (Last 7 Days)'}
          </h3>
          <div className="grid grid-cols-3 gap-4">
            <div className="bg-gray-50 p-3 rounded-lg">
              <p className="text-xs text-gray-500 mb-1">Top Topics</p>
              <div className="space-y-1">
                {(quickInsights?.top_topics || []).slice(0, 3).map(([topic, count]: [string, number]) => (
                  <div key={topic} className="text-xs">
                    <span className="font-medium">{topic}</span>
                    <span className="text-gray-500 ml-1">({count})</span>
                  </div>
                ))}
              </div>
            </div>
            <div className="bg-gray-50 p-3 rounded-lg">
              <p className="text-xs text-gray-500 mb-1">Sentiment</p>
              <div className="space-y-1">
                {Object.entries(quickInsights.sentiment_distribution || {}).map(([sent, count]) => (
                  <div key={sent} className="text-xs">
                    <span className="font-medium capitalize">{sent}</span>
                    <span className="text-gray-500 ml-1">({count as number})</span>
                  </div>
                ))}
              </div>
            </div>
            <div className="bg-gray-50 p-3 rounded-lg">
              <p className="text-xs text-gray-500 mb-1">Top Ministries</p>
              <div className="space-y-1">
                {(quickInsights?.top_ministries || []).slice(0, 3).map(([ministry, count]: [string, number]) => (
                  <div key={ministry} className="text-xs">
                    <span className="font-medium">{ministry}</span>
                    <span className="text-gray-500 ml-1">({count})</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
          </div>
        )}

        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 && (
          <div className="text-center py-12">
            <Sparkles className="w-12 h-12 text-gray-400 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-2">
              {language === 'hi' ? 'आरंभ करने के लिए एक प्रश्न पूछें' : 'Ask a question to get started'}
            </h3>
            <p className="text-sm text-gray-500 mb-6">
              {language === 'hi' 
                ? 'नीचे सुझाव देखें या अपना प्रश्न टाइप करें' 
                : 'See suggestions below or type your own question'}
            </p>
          </div>
        )}

        {messages.map(message => (
          <div key={message.id} className={`flex ${message.type === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-3xl rounded-lg p-4 ${
              message.type === 'user' 
                ? 'bg-indigo-600 text-white' 
                : 'bg-white border border-gray-200'
            }`}>
              <p className="text-sm whitespace-pre-wrap">{message.content}</p>
              
              {message.confidence !== undefined && (
                <div className="mt-2 text-xs opacity-75">
                  Confidence: {(message.confidence * 100).toFixed(0)}%
                </div>
              )}

              {message.sources && Array.isArray(message.sources) && message.sources.length > 0 && (
                <div className="mt-4 pt-3 border-t border-gray-200">
                  <p className="text-xs font-medium text-gray-700 mb-2 flex items-center">
                    <BookOpen className="w-3 h-3 mr-1" />
                    Sources ({message.sources.length}):
                  </p>
                  <div className="space-y-2">
                    {message.sources.slice(0, 3).map((source, idx) => (
                      <a
                        key={idx}
                        href={source.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="block text-xs p-2 bg-gray-50 rounded hover:bg-gray-100 transition-colors"
                      >
                        <div className="font-medium text-indigo-600 hover:underline">
                          {source.title || source.source}
                        </div>
                        {source.is_goi && (
                          <div className="text-gray-600 mt-1">
                            Government of India
                          </div>
                        )}
                        <div className="text-gray-500 mt-1">
                          {source.language} • {source.sentiment || 'neutral'}
                        </div>
                      </a>
                    ))}
                  </div>
                </div>
              )}

              <div className="mt-2 text-xs opacity-60">
                {message.timestamp.toLocaleTimeString()}
              </div>
            </div>
          </div>
        ))}

        {isLoading && (
          <div className="flex justify-start">
            <div className="bg-white border border-gray-200 rounded-lg p-4">
              <Loader2 className="w-5 h-5 animate-spin text-indigo-600" />
            </div>
          </div>
        )}

          <div ref={messagesEndRef} />
        </div>

        {/* Suggestions (shown when no messages) */}
        {messages.length === 0 && Array.isArray(suggestions) && suggestions.length > 0 && (
        <div className="bg-white border-t border-gray-200 p-4">
          <p className="text-xs font-medium text-gray-700 mb-2">
            {language === 'hi' ? 'सुझाव:' : 'Suggestions:'}
          </p>
          <div className="flex flex-wrap gap-2">
            {suggestions.slice(0, 4).map((suggestion, idx) => (
              <button
                key={idx}
                onClick={() => handleSuggestionClick(suggestion)}
                className="text-xs bg-gray-100 hover:bg-gray-200 text-gray-700 px-3 py-1.5 rounded-full transition-colors"
              >
                {suggestion}
              </button>
            ))}
          </div>
          </div>
        )}

        {/* Input */}
        <div className="bg-white border-t border-gray-200 p-4">
        <form onSubmit={handleSubmit} className="flex space-x-2">
          <input
            type="text"
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            placeholder={language === 'hi' ? 'अपना प्रश्न यहां टाइप करें...' : 'Type your question here...'}
            className="flex-1 px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
            disabled={isLoading}
          />
          <button
            type="submit"
            disabled={isLoading || !inputValue.trim()}
            className="px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            <Send className="w-5 h-5" />
          </button>
          </form>
        </div>
      </div>
    </div>
  );
};

export default RAGAssistant;
