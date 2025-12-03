import { Search, Settings, Menu, Newspaper } from 'lucide-react';

interface NavbarProps {
  onToggleSidebar: () => void;
  onSettingsClick?: () => void;
}

export default function Navbar({ onToggleSidebar, onSettingsClick }: NavbarProps) {
  const userRaw = typeof window !== 'undefined' ? localStorage.getItem('newsscope_user') : null;
  const user = userRaw ? JSON.parse(userRaw) as { username?: string; userType?: string } : null;
  const initials = user?.username ? user.username.charAt(0).toUpperCase() : 'A';
  const displayName = user?.username ? user.username : 'Admin User';
  const email = user?.userType === 'pib_officer' ? 'pib@gov.in' : 'admin@gov.in';
  return (
    <nav className="bg-white border-b border-gray-200 px-6 py-4 flex items-center justify-between">
      <div className="flex items-center space-x-4">
        <button
          onClick={onToggleSidebar}
          className="p-2 text-gray-600 hover:text-gray-900 hover:bg-gray-100 rounded-lg transition-colors"
        >
          <Menu className="w-5 h-5" />
        </button>
        
        <div className="flex items-center space-x-3">
          <div className="w-8 h-8 bg-gradient-to-br from-orange-500 to-green-600 rounded-lg flex items-center justify-center">
            <Newspaper className="text-white w-5 h-5" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-gray-900">NewsScope India</h1>
            <p className="text-sm text-gray-500">360° Regional News Monitoring</p>
          </div>
        </div>
      </div>

      <div className="flex items-center space-x-4">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400 w-4 h-4" />
          <input
            type="text"
            placeholder="Search news articles..."
            className="pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 w-80"
          />
        </div>
        
        <button 
          onClick={onSettingsClick}
          className="p-2 text-gray-600 hover:text-gray-900 hover:bg-gray-100 rounded-lg transition-colors relative group"
          title="Settings"
        >
          <Settings className="w-5 h-5" />
          <span className="absolute bottom-full right-0 mb-2 px-2 py-1 text-xs text-white bg-gray-900 rounded opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap">
            Settings
          </span>
        </button>
        
        <div className="relative group">
          <button className="w-8 h-8 bg-gradient-to-br from-orange-500 to-green-600 rounded-full flex items-center justify-center text-white font-bold text-sm">
            {initials}
          </button>
          <div className="absolute right-0 top-full mt-2 w-48 bg-white rounded-lg shadow-lg border border-gray-200 opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-200 z-50">
            <div className="p-3 border-b border-gray-200">
              <p className="font-medium text-gray-900">{displayName}</p>
              <p className="text-sm text-gray-600">{email}</p>
            </div>
            <div className="p-2">
              <button
                onClick={() => {
                  localStorage.removeItem('newsscope_user');
                  window.location.href = '/login';
                }}
                className="w-full text-left px-3 py-2 text-sm text-red-600 hover:bg-red-50 rounded-lg transition-colors"
              >
                Sign Out
              </button>
            </div>
          </div>
        </div>
      </div>
    </nav>
  );
}
