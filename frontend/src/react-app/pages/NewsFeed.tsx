import { useState } from 'react';
import { useApi } from '@/react-app/hooks/useApi';
import NewsCard from '@/react-app/components/NewsCard';
import LanguageSelector from '@/react-app/components/LanguageSelector';
import LoadingSpinner from '@/react-app/components/LoadingSpinner';
import EmptyState from '@/react-app/components/EmptyState';
import BackToTop from '@/react-app/components/BackToTop';

import { NewsArticle } from '@/shared/types';
import { Search, Filter, Wifi, WifiOff, TrendingUp, TrendingDown, Minus, Newspaper } from 'lucide-react';

export default function NewsFeed() {
  const [filters, setFilters] = useState({
    search: '',
    category: '',
    sentiment: '',
    language: 'all',
    region: '',
  });

  const [appliedFilters, setAppliedFilters] = useState(filters);
  const [autoRefresh, setAutoRefresh] = useState(true);
  
  const queryParams = new URLSearchParams();
  queryParams.set('limit', '200');
  if (appliedFilters.search) queryParams.set('q', appliedFilters.search);
  if (appliedFilters.category) queryParams.set('category', appliedFilters.category);
  if (appliedFilters.sentiment) queryParams.set('sentiment', appliedFilters.sentiment);
  if (appliedFilters.language && appliedFilters.language !== 'all') queryParams.set('language', appliedFilters.language);
  if (appliedFilters.region) queryParams.set('region', appliedFilters.region);
  
  // Auto-refresh every 2 minutes (120000ms) if enabled
  const refreshInterval = autoRefresh ? 120000 : undefined;
  
  const { data, loading, error, refetch } = useApi<{items: NewsArticle[], total: number}>(
    `/news?${queryParams.toString()}`,
    [appliedFilters],
    refreshInterval
  );
  
  // Fetch language stats
  const { data: languageStats } = useApi<Array<{ language: string; language_name: string; count: number }>>(
    '/analytics/languages',
    []
  );
  

  
  const articles = data?.items || [];
  const totalArticles = data?.total || 0;

  const handleFilterChange = (key: string, value: string) => {
    setFilters(prev => ({ ...prev, [key]: value }));
  };
  
  const handleLanguageChange = (language: string) => {
    setFilters(prev => ({ ...prev, language }));
    setAppliedFilters(prev => ({ ...prev, language }));
  };

  const applyFilters = () => {
    setAppliedFilters(filters);
  };

  const clearFilters = () => {
    const emptyFilters = {
      search: '',
      category: '',
      sentiment: '',
      language: 'all',
      region: '',
    };
    setFilters(emptyFilters);
    setAppliedFilters(emptyFilters);
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">News Feed</h1>
          <p className="text-gray-600 mt-1">
            Real-time news articles from Indian government sources and regional media.
            {autoRefresh && " Auto-refreshing every 2 minutes."}
          </p>
        </div>
        
        <div className="flex items-center space-x-4">
          <button
            onClick={() => setAutoRefresh(!autoRefresh)}
            className={`flex items-center space-x-2 px-4 py-2 rounded-lg transition-colors ${
              autoRefresh
                ? 'bg-green-600 text-white hover:bg-green-700' 
                : 'bg-gray-200 text-gray-700 hover:bg-gray-300'
            }`}
          >
            {autoRefresh ? <Wifi className="w-4 h-4" /> : <WifiOff className="w-4 h-4" />}
            <span>{autoRefresh ? 'Auto-Refresh On' : 'Auto-Refresh Off'}</span>
          </button>
          <button
            onClick={refetch}
            className="flex items-center space-x-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
          >
            <Search className="w-4 h-4" />
            <span>Refresh Now</span>
          </button>
        </div>
      </div>


      {/* Quick Sentiment Filter Pills */}
      <div className="bg-gradient-to-r from-gray-50 to-white rounded-lg border border-gray-200 p-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <span className="text-sm font-medium text-gray-700">Quick Filter:</span>
            <div className="flex items-center space-x-2">
              <button
                onClick={() => {
                  setFilters(prev => ({ ...prev, sentiment: '' }));
                  setAppliedFilters(prev => ({ ...prev, sentiment: '' }));
                }}
                className={`px-4 py-1.5 rounded-full text-sm font-medium transition-all ${
                  appliedFilters.sentiment === ''
                    ? 'bg-blue-600 text-white shadow-md'
                    : 'bg-white text-gray-700 border border-gray-300 hover:border-blue-400'
                }`}
              >
                All News
              </button>
              <button
                onClick={() => {
                  setFilters(prev => ({ ...prev, sentiment: 'positive' }));
                  setAppliedFilters(prev => ({ ...prev, sentiment: 'positive' }));
                }}
                className={`px-4 py-1.5 rounded-full text-sm font-medium transition-all flex items-center space-x-1 ${
                  appliedFilters.sentiment === 'positive'
                    ? 'bg-green-600 text-white shadow-md'
                    : 'bg-white text-green-700 border border-green-300 hover:border-green-500'
                }`}
              >
                <TrendingUp className="w-4 h-4" />
                <span>Positive</span>
              </button>
              <button
                onClick={() => {
                  setFilters(prev => ({ ...prev, sentiment: 'neutral' }));
                  setAppliedFilters(prev => ({ ...prev, sentiment: 'neutral' }));
                }}
                className={`px-4 py-1.5 rounded-full text-sm font-medium transition-all flex items-center space-x-1 ${
                  appliedFilters.sentiment === 'neutral'
                    ? 'bg-blue-600 text-white shadow-md'
                    : 'bg-white text-blue-700 border border-blue-300 hover:border-blue-500'
                }`}
              >
                <Minus className="w-4 h-4" />
                <span>Neutral</span>
              </button>
              <button
                onClick={() => {
                  setFilters(prev => ({ ...prev, sentiment: 'negative' }));
                  setAppliedFilters(prev => ({ ...prev, sentiment: 'negative' }));
                }}
                className={`px-4 py-1.5 rounded-full text-sm font-medium transition-all flex items-center space-x-1 ${
                  appliedFilters.sentiment === 'negative'
                    ? 'bg-red-600 text-white shadow-md'
                    : 'bg-white text-red-700 border border-red-300 hover:border-red-500'
                }`}
              >
                <TrendingDown className="w-4 h-4" />
                <span>Negative</span>
              </button>
            </div>
          </div>
          {appliedFilters.sentiment && (
            <span className="text-xs text-gray-500">
              Showing {appliedFilters.sentiment} sentiment articles
            </span>
          )}
        </div>
      </div>

      {/* Filters */}
      <div className="bg-white rounded-lg border border-gray-200 p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold text-gray-900 flex items-center">
            <Filter className="w-5 h-5 mr-2" />
            Filters
          </h3>
          <p className="text-sm text-gray-500">
            Use filters to find specific news by category, sentiment, language, or region
          </p>
        </div>
        
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4 mb-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Search</label>
            <div className="relative">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400 w-4 h-4" />
              <input
                type="text"
                placeholder="Search articles..."
                value={filters.search}
                onChange={(e) => handleFilterChange('search', e.target.value)}
                className="pl-10 w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Category</label>
            <select
              value={filters.category}
              onChange={(e) => handleFilterChange('category', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            >
              <option value="">All Categories</option>
              <option value="Health">Health</option>
              <option value="Education">Education</option>
              <option value="Policy">Policy</option>
              <option value="Governance">Governance</option>
              <option value="Economy">Economy</option>
              <option value="Technology">Technology</option>
              <option value="Environment">Environment</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Sentiment</label>
            <select
              value={filters.sentiment}
              onChange={(e) => handleFilterChange('sentiment', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            >
              <option value="">All Sentiments</option>
              <option value="positive">Positive</option>
              <option value="neutral">Neutral</option>
              <option value="negative">Negative</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Language</label>
            <LanguageSelector
              selectedLanguage={filters.language}
              onLanguageChange={handleLanguageChange}
              languageStats={languageStats || []}
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Region</label>
            <select
              value={filters.region}
              onChange={(e) => handleFilterChange('region', e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            >
              <option value="">All Regions</option>
              <option value="North India">North India</option>
              <option value="South India">South India</option>
              <option value="East India">East India</option>
              <option value="West India">West India</option>
              <option value="Central India">Central India</option>
              <option value="Northeast India">Northeast India</option>
            </select>
          </div>
        </div>

        <div className="flex space-x-4">
          <button
            onClick={applyFilters}
            className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
          >
            Apply Filters
          </button>
          <button
            onClick={clearFilters}
            className="px-6 py-2 border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors"
          >
            Clear All
          </button>
        </div>
      </div>

      {/* News Articles */}
      {loading ? (
        <LoadingSpinner message="Loading news articles..." />
      ) : error ? (
        <div className="bg-red-50 border border-red-200 rounded-lg p-6">
          <h3 className="text-red-800 font-medium">Error loading news articles</h3>
          <p className="text-red-600 text-sm mt-1">{error}</p>
        </div>
      ) : !articles || articles.length === 0 ? (
        <EmptyState
          icon={Newspaper}
          title="No news articles found"
          description="Try adjusting your filters or check back later for new government news updates."
          action={{
            label: "Clear Filters",
            onClick: clearFilters
          }}
        />
      ) : (
        <div className="space-y-4">
          <div className="flex items-center justify-between bg-gradient-to-r from-blue-50 to-purple-50 px-4 py-3 rounded-lg border border-blue-200">
            <span className="text-sm font-medium text-blue-900">
              Found {totalArticles} article{totalArticles !== 1 ? 's' : ''} • Showing {articles.length}
            </span>
            <span className="text-xs text-blue-700">
              {appliedFilters.sentiment && `${appliedFilters.sentiment} sentiment • `}
              {appliedFilters.category && `${appliedFilters.category} • `}
              {appliedFilters.language !== 'all' && appliedFilters.language && `${appliedFilters.language} language`}
            </span>
          </div>
          
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {articles.map((article) => (
              <NewsCard key={article.id} article={article} />
            ))}
          </div>
          
          {/* Pagination Info */}
          <div className="flex items-center justify-center bg-white px-4 py-3 rounded-lg border border-gray-200 mt-6">
            <span className="text-sm text-gray-700">
              Showing 1 to {articles.length} of {totalArticles} articles
            </span>
          </div>
        </div>
      )}
      
      <BackToTop />
    </div>
  );
}
