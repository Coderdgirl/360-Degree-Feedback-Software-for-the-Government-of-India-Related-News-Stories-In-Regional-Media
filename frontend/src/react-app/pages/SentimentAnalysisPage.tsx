import { useApi } from '@/react-app/hooks/useApi';
import { TrendingUp, TrendingDown, Minus, Loader2, RefreshCw, Clock, Download, BarChart3 } from 'lucide-react';
import { PieChart, Pie, Cell, BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { DashboardStats } from '@/shared/types';
import { useState } from 'react';

const COLORS = {
  positive: '#10B981',
  neutral: '#6B7280',
  negative: '#EF4444'
};

export default function SentimentAnalysisPage() {
  const [lastUpdated] = useState(new Date());
  const { data: stats, loading, error, refetch } = useApi<DashboardStats>('/metrics', [], 120000);

  // Transform data from metrics endpoint
  const data = stats ? {
    total_articles: stats.totalArticles || 0,
    positive_count: stats.sentimentTrends.reduce((sum, day) => sum + day.positive, 0),
    negative_count: stats.sentimentTrends.reduce((sum, day) => sum + day.negative, 0),
    neutral_count: stats.sentimentTrends.reduce((sum, day) => sum + day.neutral, 0),
    average_sentiment: stats.averageSentiment || 0,
    daily_trends: stats.sentimentTrends.slice(-7)
  } : null;

  const handleExport = () => {
    if (!data) return;
    
    const csvData = [
      ['Metric', 'Value'],
      ['Total Articles', data.total_articles.toString()],
      ['Positive Count', data.positive_count.toString()],
      ['Negative Count', data.negative_count.toString()],
      ['Neutral Count', data.neutral_count.toString()],
      ['Average Sentiment', data.average_sentiment.toFixed(3)],
      [''],
      ['Date', 'Positive', 'Negative', 'Neutral'],
      ...data.daily_trends.map(day => [day.date, day.positive.toString(), day.negative.toString(), day.neutral.toString()])
    ];
    
    const csvContent = csvData.map(row => row.join(',')).join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `sentiment-analysis-${new Date().toISOString().split('T')[0]}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading && !data) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="flex items-center space-x-2 text-gray-600">
          <Loader2 className="w-6 h-6 animate-spin" />
          <span>Loading sentiment analytics...</span>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-6">
        <h3 className="text-red-800 font-medium">Error loading sentiment data</h3>
        <p className="text-red-600 text-sm mt-1">{error}</p>
      </div>
    );
  }

  const pieData = [
    { name: 'Positive', value: data?.positive_count || 0, color: COLORS.positive },
    { name: 'Neutral', value: data?.neutral_count || 0, color: COLORS.neutral },
    { name: 'Negative', value: data?.negative_count || 0, color: COLORS.negative }
  ];

  const total = (data?.positive_count || 0) + (data?.neutral_count || 0) + (data?.negative_count || 0);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 flex items-center">
            <BarChart3 className="w-8 h-8 mr-3 text-blue-600" />
            Sentiment Analytics Dashboard
          </h1>
          <p className="text-gray-600 mt-1">Real-time sentiment analysis across government news coverage</p>
          <div className="flex items-center space-x-2 mt-2 text-sm text-gray-500">
            <Clock className="w-4 h-4" />
            <span>Last updated: Just now</span>
          </div>
        </div>
        <div className="flex items-center space-x-3">
          <button
            onClick={handleExport}
            disabled={!data}
            className="flex items-center space-x-2 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors disabled:opacity-50"
          >
            <Download className="w-4 h-4" />
            <span>Export Results</span>
          </button>
          <button
            onClick={refetch}
            disabled={loading}
            className="flex items-center space-x-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
        <div className="bg-white rounded-xl p-6 border border-gray-200">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Total Articles</p>
              <p className="text-3xl font-bold text-gray-900 mt-2">{data?.total_articles || 0}</p>
            </div>
            <BarChart3 className="w-8 h-8 text-blue-600" />
          </div>
        </div>

        <div className="bg-gradient-to-br from-green-50 to-green-100 rounded-xl p-6 border border-green-200">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-green-700">Positive</p>
              <p className="text-3xl font-bold text-green-900 mt-2">{data?.positive_count || 0}</p>
              <p className="text-xs text-green-600 mt-1">
                {total > 0 ? Math.round(((data?.positive_count || 0) / total) * 100) : 0}%
              </p>
            </div>
            <TrendingUp className="w-8 h-8 text-green-600" />
          </div>
        </div>

        <div className="bg-gradient-to-br from-gray-50 to-gray-100 rounded-xl p-6 border border-gray-200">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-700">Neutral</p>
              <p className="text-3xl font-bold text-gray-900 mt-2">{data?.neutral_count || 0}</p>
              <p className="text-xs text-gray-600 mt-1">
                {total > 0 ? Math.round(((data?.neutral_count || 0) / total) * 100) : 0}%
              </p>
            </div>
            <Minus className="w-8 h-8 text-gray-600" />
          </div>
        </div>

        <div className="bg-gradient-to-br from-red-50 to-red-100 rounded-xl p-6 border border-red-200">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-red-700">Negative</p>
              <p className="text-3xl font-bold text-red-900 mt-2">{data?.negative_count || 0}</p>
              <p className="text-xs text-red-600 mt-1">
                {total > 0 ? Math.round(((data?.negative_count || 0) / total) * 100) : 0}%
              </p>
            </div>
            <TrendingDown className="w-8 h-8 text-red-600" />
          </div>
        </div>

        <div className="bg-gradient-to-br from-blue-50 to-blue-100 rounded-xl p-6 border border-blue-200">
          <div>
            <p className="text-sm font-medium text-blue-700">Avg Sentiment</p>
            <p className="text-3xl font-bold text-blue-900 mt-2">{data?.average_sentiment?.toFixed(3) || '0.000'}</p>
            <p className="text-xs text-blue-600 mt-1">
              {(data?.average_sentiment || 0) > 0 ? 'Positive Trend' : (data?.average_sentiment || 0) < 0 ? 'Negative Trend' : 'Neutral'}
            </p>
          </div>
        </div>
      </div>

      {/* Charts Row 1: Pie Chart and Bar Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Pie Chart */}
        <div className="bg-white rounded-xl p-6 border border-gray-200">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Sentiment Distribution</h3>
          <ResponsiveContainer width="100%" height={300}>
            <PieChart>
              <Pie
                data={pieData}
                cx="50%"
                cy="50%"
                labelLine={false}
                label={({ name, percent }) => `${name}: ${(percent * 100).toFixed(0)}%`}
                outerRadius={100}
                fill="#8884d8"
                dataKey="value"
                animationDuration={800}
              >
                {pieData.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
        </div>

        {/* Bar Chart */}
        <div className="bg-white rounded-xl p-6 border border-gray-200">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Sentiment Comparison</h3>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={pieData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" />
              <YAxis />
              <Tooltip />
              <Bar dataKey="value" fill="#3B82F6" animationDuration={800}>
                {pieData.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={entry.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Line Chart - Daily Trends */}
      <div className="bg-white rounded-xl p-6 border border-gray-200">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">7-Day Sentiment Trends</h3>
        <ResponsiveContainer width="100%" height={350}>
          <LineChart data={data?.daily_trends || []}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="date" />
            <YAxis />
            <Tooltip />
            <Legend />
            <Line 
              type="monotone" 
              dataKey="positive" 
              stroke={COLORS.positive} 
              strokeWidth={2}
              dot={{ r: 4 }}
              animationDuration={800}
            />
            <Line 
              type="monotone" 
              dataKey="neutral" 
              stroke={COLORS.neutral} 
              strokeWidth={2}
              dot={{ r: 4 }}
              animationDuration={800}
            />
            <Line 
              type="monotone" 
              dataKey="negative" 
              stroke={COLORS.negative} 
              strokeWidth={2}
              dot={{ r: 4 }}
              animationDuration={800}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* Key Insights */}
      <div className="bg-white rounded-xl p-6 border border-gray-200">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Key Insights</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="space-y-2">
            <h4 className="font-medium text-gray-900">Dominant Sentiment</h4>
            <p className="text-2xl font-bold" style={{ color: 
              (data?.positive_count || 0) > (data?.negative_count || 0) && (data?.positive_count || 0) > (data?.neutral_count || 0) ? COLORS.positive :
              (data?.negative_count || 0) > (data?.positive_count || 0) && (data?.negative_count || 0) > (data?.neutral_count || 0) ? COLORS.negative :
              COLORS.neutral
            }}>
              {(data?.positive_count || 0) > (data?.negative_count || 0) && (data?.positive_count || 0) > (data?.neutral_count || 0) ? 'Positive' :
               (data?.negative_count || 0) > (data?.positive_count || 0) && (data?.negative_count || 0) > (data?.neutral_count || 0) ? 'Negative' :
               'Neutral'}
            </p>
          </div>

          <div className="space-y-2">
            <h4 className="font-medium text-gray-900">Sentiment Ratio</h4>
            <p className="text-sm text-gray-600">
              Positive to Negative: <span className="font-bold text-gray-900">
                {(data?.negative_count || 0) > 0 ? ((data?.positive_count || 0) / (data?.negative_count || 0)).toFixed(2) : 'N/A'}
              </span>
            </p>
          </div>

          <div className="space-y-2">
            <h4 className="font-medium text-gray-900">Coverage Period</h4>
            <p className="text-sm text-gray-600">Last 7 days of news analysis</p>
          </div>
        </div>
      </div>
    </div>
  );
}
