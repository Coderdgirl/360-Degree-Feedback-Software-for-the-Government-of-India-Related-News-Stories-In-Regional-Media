import { useApi } from '@/react-app/hooks/useApi';
import DashboardStats from '@/react-app/components/DashboardStats';
import SentimentChart from '@/react-app/components/SentimentChart';
import LanguageDistribution from '@/react-app/components/LanguageDistribution';
import CategoryChart from '@/react-app/components/CategoryChart';
import LoadingSpinner from '@/react-app/components/LoadingSpinner';
import { DashboardStats as DashboardStatsType } from '@/shared/types';
import { RefreshCw, AlertCircle } from 'lucide-react';

export default function Dashboard() {
  const { data: stats, loading, error, refetch } = useApi<DashboardStatsType>('/metrics', [], 180000);

  const handleRefresh = () => {
    refetch();
  };

  if (loading && !stats) {
    return <LoadingSpinner message="Loading dashboard..." />;
  }

  if (error && !stats) {
    return (
      <div className="min-h-[400px] flex items-center justify-center">
        <div className="max-w-md w-full bg-red-50 border-2 border-red-200 rounded-xl p-8 text-center">
          <div className="w-16 h-16 bg-red-100 rounded-full flex items-center justify-center mx-auto mb-4">
            <AlertCircle className="w-8 h-8 text-red-600" />
          </div>
          <h3 className="text-xl font-bold text-red-800 mb-2">Dashboard Unavailable</h3>
          <p className="text-red-600 text-sm mb-4">{error}</p>
          <p className="text-gray-600 text-sm mb-6">
            The backend API might be down or the database is not connected. 
            Click retry or check that the backend is running on port 8000.
          </p>
          <button
            onClick={handleRefresh}
            className="flex items-center space-x-2 px-6 py-3 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors mx-auto shadow-md"
          >
            <RefreshCw className="w-4 h-4" />
            <span>Retry</span>
          </button>
        </div>
      </div>
    );
  }

  if (!stats) {
    return <LoadingSpinner message="Loading dashboard..." />;
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Dashboard Overview</h1>
          <p className="text-gray-600 mt-1">Real-time monitoring of regional news across India</p>
        </div>
        <button
          onClick={handleRefresh}
          className="flex items-center space-x-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
        >
          <RefreshCw className="w-4 h-4" />
          <span>Refresh</span>
        </button>
      </div>

      <DashboardStats stats={stats} />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <SentimentChart data={stats.sentimentTrends} />
        <LanguageDistribution data={stats.languageDistribution} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-1 gap-6">
        <CategoryChart data={stats.topCategories} />
      </div>
    </div>
  );
}
