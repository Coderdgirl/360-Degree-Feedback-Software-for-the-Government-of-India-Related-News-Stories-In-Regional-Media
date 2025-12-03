import { 
  BarChart3, 
  Globe, 
  TrendingUp, 
  Map, 
  Filter, 
  Settings, 
  FileText,
  Languages,
  Target,
  AlertTriangle,
  MessageSquare
} from 'lucide-react';
import clsx from 'clsx';
import { useApi } from '@/react-app/hooks/useApi';

interface SidebarProps {
  isOpen: boolean;
  activeTab: string;
  onTabChange: (tab: string) => void;
}

const menuItems = [
  { id: 'dashboard', label: 'Dashboard', icon: BarChart3 },
  { id: 'news', label: 'News Feed', icon: FileText },
  { id: 'assistant', label: 'AI Assistant', icon: MessageSquare },
  { id: 'alerts', label: 'PIB Alerts', icon: AlertTriangle, showBadge: true },
  { id: 'sentiment', label: 'Sentiment Analysis', icon: TrendingUp },
  { id: 'geography', label: 'Geographic View', icon: Map },
  { id: 'languages', label: 'Language Insights', icon: Languages },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export default function Sidebar({ isOpen, activeTab, onTabChange }: SidebarProps) {
  // Fetch unread alert count (requires authentication)
  const { data: alertCountData } = useApi<{ count: number }>('/pib/alerts/count/unread', [], undefined, true);
  const unreadAlertCount = alertCountData?.count || 0;

  return (
    <aside className={clsx(
      "bg-gray-900 text-white transition-all duration-300 flex flex-col",
      isOpen ? "w-64" : "w-16"
    )}>
      <div className="p-4 border-b border-gray-700">
        <div className="flex items-center space-x-3">
          <Globe className="w-8 h-8 text-blue-400 flex-shrink-0" />
          {isOpen && (
            <div>
              <h2 className="font-bold text-lg">NewsScope</h2>
              <p className="text-gray-400 text-sm">PIB Dashboard</p>
            </div>
          )}
        </div>
      </div>

      <nav className="flex-1 pt-6">
        <ul className="space-y-2 px-3">
          {menuItems.map((item) => {
            const Icon = item.icon;
            const showBadge = item.showBadge && unreadAlertCount > 0;
            
            return (
              <li key={item.id}>
                <button
                  onClick={() => onTabChange(item.id)}
                  className={clsx(
                    "w-full flex items-center px-3 py-2 rounded-lg transition-colors relative",
                    activeTab === item.id
                      ? "bg-blue-600 text-white"
                      : "text-gray-300 hover:bg-gray-800 hover:text-white"
                  )}
                >
                  <Icon className="w-5 h-5 flex-shrink-0" />
                  {isOpen && (
                    <span className="ml-3 truncate">{item.label}</span>
                  )}
                  {showBadge && (
                    <span className={clsx(
                      "absolute flex items-center justify-center rounded-full bg-red-500 text-white text-xs font-bold",
                      isOpen ? "right-2 top-2 min-w-[20px] h-5 px-1.5" : "right-0 top-0 w-3 h-3"
                    )}>
                      {isOpen && unreadAlertCount}
                    </span>
                  )}
                </button>
              </li>
            );
          })}
        </ul>
      </nav>

      <div className="p-4 border-t border-gray-700">
        <div className={clsx("flex items-center", isOpen ? "justify-between" : "justify-center")}>
          <div className="w-3 h-3 bg-green-400 rounded-full"></div>
          {isOpen && (
            <span className="text-sm text-gray-400">Live Monitoring</span>
          )}
        </div>
      </div>
    </aside>
  );
}
