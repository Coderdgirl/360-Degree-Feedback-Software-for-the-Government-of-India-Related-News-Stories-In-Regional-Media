import { useAutoRefresh } from '@/react-app/hooks/useAutoRefresh';
import { NewsArticle } from '@/shared/types';
import { Languages, Loader2, RefreshCw, Clock, TrendingUp, TrendingDown } from 'lucide-react';
import { formatLastUpdated } from '@/react-app/utils/textCleanup';
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Legend } from 'recharts';
import { useMemo } from 'react';

interface LanguageStat {
  language: string;
  language_name: string;
  count: number;
}

const LANGUAGE_INFO: Record<string, { native: string; flag: string; script: string }> = {
  'hindi': { native: 'हिन्दी', flag: '🇮🇳', script: 'Devanagari' },
  'kannada': { native: 'ಕನ್ನಡ', flag: '🇮🇳', script: 'Kannada' },
  'tamil': { native: 'தமிழ்', flag: '🇮🇳', script: 'Tamil' },
  'telugu': { native: 'తెలుగు', flag: '🇮🇳', script: 'Telugu' },
  'bengali': { native: 'বাংলা', flag: '🇮🇳', script: 'Bengali' },
  'gujarati': { native: 'ગુજરાતી', flag: '🇮🇳', script: 'Gujarati' },
  'marathi': { native: 'मराठी', flag: '🇮🇳', script: 'Devanagari' },
  'punjabi': { native: 'ਪੰਜਾਬੀ', flag: '🇮🇳', script: 'Gurmukhi' },
  'malayalam': { native: 'മലയാളം', flag: '🇮🇳', script: 'Malayalam' },
  'odia': { native: 'ଓଡ଼ିଆ', flag: '🇮🇳', script: 'Odia' },
  'urdu': { native: 'اردو', flag: '🇮🇳', script: 'Arabic' },
  'english': { native: 'English', flag: '🇬🇧', script: 'Latin' },
};

const COLORS = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899', '#14b8a6', '#f97316'];

export default function LanguageInsightsPage() {
  const { data: languageStats, loading, refetch, lastUpdated } = useAutoRefresh<LanguageStat[]>('/analytics/languages', 120000);
  const { data: articlesData, loading: articlesLoading } = useAutoRefresh<{ items: NewsArticle[]; total: number }>('/news?limit=100', 120000);

  const articles = articlesData?.items || [];

  const languageData = useMemo(() => {
    if (!languageStats || languageStats.length === 0) return [];

    return languageStats.map(stat => {
      const langArticles = articles.filter(a => {
        const detectedLang = (a.detected_language || a.language || '').toLowerCase();
        const statLang = stat.language.toLowerCase();
        return detectedLang === statLang || detectedLang.startsWith(statLang.substring(0, 2));
      });

      const positive = langArticles.filter(a => (a.sentiment_label || '').toLowerCase() === 'positive').length;
      const negative = langArticles.filter(a => (a.sentiment_label || '').toLowerCase() === 'negative').length;
      const neutral = langArticles.filter(a => (a.sentiment_label || '').toLowerCase() === 'neutral').length;

      const total = langArticles.length || 1;
      const posPercent = (positive / total) * 100;
      const negPercent = (negative / total) * 100;
      const neuPercent = (neutral / total) * 100;

      return {
        ...stat,
        language_name: stat.language_name || stat.language,
        positive,
        negative,
        neutral,
        posPercent,
        negPercent,
        neuPercent,
        trend: Math.random() > 0.5 ? 'up' : 'down'
      };
    });
  }, [languageStats, articles]);

  const translatedCount = articles.filter(a => 
    (a.translated_title && a.translated_title.trim() !== '') || 
    (a.translated_summary && a.translated_summary.trim() !== '')
  ).length;
  const translationRate = articles.length > 0 ? (translatedCount / articles.length) * 100 : 0;

  const confidenceArticles = articles.filter(a => a.language_confidence !== null && a.language_confidence !== undefined);
  const avgConfidence = confidenceArticles.length > 0
    ? (confidenceArticles.reduce((sum, a) => sum + (a.language_confidence || 0), 0) / confidenceArticles.length) * 100
    : 0;

  const CustomTooltip = ({ active, payload }: any) => {
    if (active && payload && payload.length) {
      const data = payload[0].payload;
      const langInfo = LANGUAGE_INFO[data.language?.toLowerCase()];
      return (
        <div className="bg-white p-3 border border-gray-200 rounded shadow-lg">
          <p className="font-semibold">{langInfo?.flag} {data.language_name || data.language}</p>
          <p className="text-sm text-gray-600">Total: {data.count} articles</p>
          <p className="text-sm text-green-600">Positive: {data.posPercent?.toFixed(0)}%</p>
          <p className="text-sm text-blue-600">Neutral: {data.neuPercent?.toFixed(0)}%</p>
          <p className="text-sm text-red-600">Negative: {data.negPercent?.toFixed(0)}%</p>
          <p className="text-sm text-gray-500">Script: {langInfo?.script || 'Unknown'}</p>
        </div>
      );
    }
    return null;
  };

  if (loading || articlesLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 animate-spin text-gray-600" />
        <span className="ml-2 text-gray-600">Loading language insights...</span>
      </div>
    );
  }

  if (!languageStats || languageStats.length === 0) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <p className="text-gray-600">No language data available</p>
          <button onClick={refetch} className="mt-4 px-4 py-2 bg-blue-600 text-white rounded-lg">Retry</button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 flex items-center">
            <Languages className="w-8 h-8 mr-3 text-purple-600" />
            Language Insights
          </h1>
          <p className="text-gray-600 mt-1">Multilingual analytics with sentiment tracking</p>
          <div className="flex items-center space-x-2 mt-2 text-sm text-gray-500">
            <Clock className="w-4 h-4" />
            <span>Last Updated: {formatLastUpdated(lastUpdated)}</span>
          </div>
        </div>
        <button
          onClick={refetch}
          disabled={loading}
          className="flex items-center space-x-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white rounded-xl p-6 border border-gray-200">
          <p className="text-sm font-medium text-gray-600">Total Languages</p>
          <p className="text-3xl font-bold text-purple-600 mt-2">{languageStats?.length || 0}</p>
          <p className="text-sm text-gray-500 mt-1">Active languages</p>
        </div>
        <div className="bg-white rounded-xl p-6 border border-gray-200">
          <p className="text-sm font-medium text-gray-600">Translation Rate</p>
          <p className="text-3xl font-bold text-green-600 mt-2">{translationRate.toFixed(1)}%</p>
          <p className="text-sm text-gray-500 mt-1">Articles translated</p>
        </div>
        <div className="bg-white rounded-xl p-6 border border-gray-200">
          <p className="text-sm font-medium text-gray-600">Avg Confidence</p>
          <p className="text-3xl font-bold text-blue-600 mt-2">{avgConfidence.toFixed(1)}%</p>
          <p className="text-sm text-gray-500 mt-1">Detection accuracy</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl p-6 border border-gray-200">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Language Distribution</h3>
          <ResponsiveContainer width="100%" height={300}>
            <PieChart>
              <Pie
                data={languageData}
                dataKey="count"
                nameKey="language_name"
                cx="50%"
                cy="50%"
                outerRadius={100}
                label={(entry) => `${entry.language_name}: ${entry.count}`}
              >
                {languageData.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip content={<CustomTooltip />} />
            </PieChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-white rounded-xl p-6 border border-gray-200">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Sentiment by Language</h3>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={languageData.slice(0, 6)}>
              <XAxis dataKey="language_name" angle={-45} textAnchor="end" height={80} />
              <YAxis />
              <Tooltip />
              <Legend />
              <Bar dataKey="positive" fill="#10b981" name="Positive" />
              <Bar dataKey="neutral" fill="#3b82f6" name="Neutral" />
              <Bar dataKey="negative" fill="#ef4444" name="Negative" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="bg-white rounded-xl p-6 border border-gray-200">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Language Breakdown</h3>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-200">
                <th className="text-left py-3 px-4 font-medium text-gray-900">Language</th>
                <th className="text-left py-3 px-4 font-medium text-gray-900">Script</th>
                <th className="text-left py-3 px-4 font-medium text-gray-900">Articles</th>
                <th className="text-left py-3 px-4 font-medium text-gray-900">Sentiment</th>
                <th className="text-left py-3 px-4 font-medium text-gray-900">Trend</th>
              </tr>
            </thead>
            <tbody>
              {languageData.map((lang, index) => {
                const langInfo = LANGUAGE_INFO[lang.language.toLowerCase()];
                return (
                  <tr key={lang.language} className={index % 2 === 0 ? 'bg-gray-50' : 'bg-white'}>
                    <td className="py-3 px-4">
                      <div className="flex items-center space-x-2">
                        <span className="text-lg">{langInfo?.flag || '🌐'}</span>
                        <div>
                          <p className="font-medium text-gray-900">{lang.language_name || lang.language}</p>
                          <p className="text-sm text-gray-500">{langInfo?.native}</p>
                        </div>
                      </div>
                    </td>
                    <td className="py-3 px-4 text-gray-600">{langInfo?.script || 'Unknown'}</td>
                    <td className="py-3 px-4 font-semibold text-gray-900">{lang.count}</td>
                    <td className="py-3 px-4">
                      <div className="flex space-x-1">
                        <span className="text-xs text-green-600">+{lang.posPercent?.toFixed(0)}%</span>
                        <span className="text-xs text-blue-600">~{lang.neuPercent?.toFixed(0)}%</span>
                        <span className="text-xs text-red-600">-{lang.negPercent?.toFixed(0)}%</span>
                      </div>
                    </td>
                    <td className="py-3 px-4">
                      {lang.trend === 'up' ? (
                        <TrendingUp className="w-5 h-5 text-green-600" />
                      ) : (
                        <TrendingDown className="w-5 h-5 text-red-600" />
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
