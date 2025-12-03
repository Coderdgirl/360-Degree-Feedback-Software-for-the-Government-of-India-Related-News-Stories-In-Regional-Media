import { TrendingUp, FileText, Globe, BarChart } from 'lucide-react';

interface StatsCardProps {
  title: string;
  value: string | number;
  change?: string;
  trend?: 'up' | 'down' | 'neutral';
  icon: React.ComponentType<{ className?: string }>;
  color: string;
}

function StatsCard({ title, value, change, trend, icon: Icon, color }: StatsCardProps) {
  return (
    <div className="bg-white rounded-xl p-6 border border-gray-200 hover:shadow-lg transition-shadow">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm font-medium text-gray-600">{title}</p>
          <p className="text-2xl font-bold text-gray-900 mt-1">{value}</p>
          {change && (
            <p className={`text-sm mt-1 flex items-center ${
              trend === 'up' ? 'text-green-600' : 
              trend === 'down' ? 'text-red-600' : 'text-gray-600'
            }`}>
              {change}
            </p>
          )}
        </div>
        <div className={`p-3 rounded-lg ${color}`}>
          <Icon className="w-6 h-6 text-white" />
        </div>
      </div>
    </div>
  );
}

interface DashboardStatsProps {
  stats: {
    totalArticles: number;
    todayArticles: number;
    averageSentiment: number;
    topCategories: Array<{ category: string; count: number }>;
    totalChangePercent?: number | null;
    todayChangePercent?: number | null;
  };
}

export default function DashboardStats({ stats }: DashboardStatsProps) {
  // Handle null/undefined stats
  if (!stats) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <div className="text-gray-500">Loading statistics...</div>
      </div>
    );
  }

  const sentimentLabel = stats.averageSentiment > 0.1 ? 'Positive' : 
                        stats.averageSentiment < -0.1 ? 'Negative' : 'Neutral';
  
  const topCategory = stats.topCategories && stats.topCategories.length > 0 
    ? stats.topCategories[0].category 
    : 'General';
  
  // Format percentage change text
  const formatChangeText = (percent: number | null | undefined, period: string) => {
    if (percent === null || percent === undefined) {
      return null;
    }
    const sign = percent >= 0 ? '+' : '';
    return `${sign}${percent}% from ${period}`;
  };
  
  const totalChange = formatChangeText(stats.totalChangePercent, 'last month');
  const todayChange = formatChangeText(stats.todayChangePercent, 'yesterday');
  
  // Determine trend direction
  const getTrend = (percent: number | null | undefined): 'up' | 'down' | 'neutral' => {
    if (percent === null || percent === undefined) return 'neutral';
    if (percent > 0) return 'up';
    if (percent < 0) return 'down';
    return 'neutral';
  };
  
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
      <StatsCard
        title="Total Articles"
        value={stats.totalArticles.toLocaleString()}
        change={totalChange || undefined}
        trend={getTrend(stats.totalChangePercent)}
        icon={FileText}
        color="bg-blue-600"
      />
      
      <StatsCard
        title="Today's Articles"
        value={stats.todayArticles}
        change={todayChange || undefined}
        trend={getTrend(stats.todayChangePercent)}
        icon={Globe}
        color="bg-green-600"
      />
      
      <StatsCard
        title="Average Sentiment"
        value={sentimentLabel}
        change={`Score: ${stats.averageSentiment.toFixed(2)}`}
        trend={stats.averageSentiment > 0 ? 'up' : stats.averageSentiment < 0 ? 'down' : 'neutral'}
        icon={TrendingUp}
        color="bg-purple-600"
      />
      
      <StatsCard
        title="Top Category"
        value={topCategory}
        change={stats.topCategories && stats.topCategories.length > 0 
          ? `${stats.topCategories[0].count} articles` 
          : undefined}
        icon={BarChart}
        color="bg-orange-600"
      />
    </div>
  );
}
