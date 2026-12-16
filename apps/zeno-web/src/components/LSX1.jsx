import { useState } from 'react';
import { Outlet, NavLink, useNavigate } from 'react-router-dom';
import { getUser } from '../utils/auth';
import { 
  LayoutDashboard, 
  Receipt, 
  TrendingUp, 
  Target, 
  Settings,
  Moon,
  Sun,
  Plus,
  Upload,
  Users,
  Gift,
  HelpCircle,
  Zap,
  Menu
} from 'lucide-react';

export default function Layout() {
  const [darkMode, setDarkMode] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const navigate = useNavigate();

  const toggleDarkMode = () => {
    setDarkMode(!darkMode);
    document.documentElement.classList.toggle('dark');
  };

  // Get user info
  const user = getUser();
  const userName = (user?.full_name || user?.name || user?.fullName || '').trim() || 'User';
  const userEmail = user?.email || 'user@example.com';
  const userInitials = userName
    .split(' ')
    .filter(Boolean)
    .map(n => n[0])
    .join('')
    .toUpperCase() || 'U';

  return (
    <div className={`min-h-screen ${darkMode ? 'dark' : ''}`}>
      {/* Modern Sidebar - Apple TV Style with Collapsible Feature */}
      <aside className={`fixed left-0 top-0 h-screen bg-white/80 dark:bg-gray-900/95 backdrop-blur-2xl border-r border-gray-200/50 dark:border-gray-800/50 z-30 transition-all duration-300 ${
        sidebarCollapsed ? 'w-20' : 'w-72'
      }`}>
        {/* Logo - YOUR DIAMOND DESIGN */}
        <div className="p-6 border-b border-gray-200/50 dark:border-gray-800/50 flex items-center justify-center">
          <div className={`flex items-center gap-3 overflow-hidden transition-all ${sidebarCollapsed ? 'opacity-0 w-0' : 'opacity-100'}`}>
            {/* Your Diamond Logo */}
            <div className="relative w-12 h-12 flex-shrink-0">
              {/* Teal Diamond (45deg rotated square) */}
              <div className="absolute inset-0 bg-gradient-to-br from-[#17B5BD] to-[#0d9488] rotate-45 rounded-xl shadow-lg shadow-[#17B5BD]/25"></div>
              {/* White Rounded Square Center */}
              <div className="absolute inset-0 flex items-center justify-center">
                <div className="w-5 h-5 bg-white rounded-md shadow-inner"></div>
              </div>
            </div>
            {/* Text with Modern Fonts */}
            <div>
              <h1 className="text-2xl font-bold bg-gradient-to-r from-[#17B5BD] to-[#0d9488] bg-clip-text text-transparent tracking-tight">
                Zeno
              </h1>
              <p className="text-xs text-gray-500 dark:text-gray-400 font-medium font-body">
                Get Zen About Spending
              </p>
            </div>
          </div>
          
          {/* Just logo icon when collapsed */}
          {sidebarCollapsed && (
            <div className="relative w-10 h-10 mx-auto">
              <div className="absolute inset-0 bg-gradient-to-br from-[#17B5BD] to-[#0d9488] rotate-45 rounded-lg shadow-lg shadow-[#17B5BD]/25"></div>
              <div className="absolute inset-0 flex items-center justify-center">
                <div className="w-4 h-4 bg-white rounded-sm shadow-inner"></div>
              </div>
            </div>
          )}
        </div>

        {/* Navigation - Apple TV Style */}
        <nav className="p-4 space-y-1 flex-1 overflow-y-auto" style={{ maxHeight: 'calc(100vh - 180px)' }}>
          <NavLink
            to="/dashboard"
            className={({ isActive }) =>
              `group flex items-center ${sidebarCollapsed ? 'justify-center' : 'gap-4'} px-4 py-3.5 rounded-xl transition-all duration-200 relative ${
                isActive
                  ? 'bg-gradient-to-r from-[#17B5BD]/15 to-[#0d9488]/15 text-[#17B5BD] shadow-sm shadow-[#17B5BD]/10'
                  : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100/80 dark:hover:bg-gray-800/50'
              }`
            }
            title={sidebarCollapsed ? 'Dashboard' : ''}
          >
            {({ isActive }) => (
              <>
                <div className={`p-2 rounded-lg transition-all ${
                  isActive 
                    ? 'bg-gradient-to-br from-[#17B5BD] to-[#0d9488] shadow-lg shadow-[#17B5BD]/30' 
                    : 'bg-gray-100 dark:bg-gray-800 group-hover:bg-gray-200 dark:group-hover:bg-gray-700'
                }`}>
                  <LayoutDashboard size={20} className={isActive ? 'text-white' : ''} />
                </div>
                {!sidebarCollapsed && (
                  <span className={`font-medium ${isActive ? 'font-semibold' : ''}`}>Dashboard</span>
                )}
              </>
            )}
          </NavLink>

          <NavLink
            to="/expenses"
            className={({ isActive }) =>
              `group flex items-center ${sidebarCollapsed ? 'justify-center' : 'gap-4'} px-4 py-3.5 rounded-xl transition-all duration-200 relative ${
                isActive
                  ? 'bg-gradient-to-r from-[#17B5BD]/15 to-[#0d9488]/15 text-[#17B5BD] shadow-sm shadow-[#17B5BD]/10'
                  : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100/80 dark:hover:bg-gray-800/50'
              }`
            }
            title={sidebarCollapsed ? 'Expenses' : ''}
          >
            {({ isActive }) => (
              <>
                <div className={`p-2 rounded-lg transition-all ${
                  isActive 
                    ? 'bg-gradient-to-br from-[#17B5BD] to-[#0d9488] shadow-lg shadow-[#17B5BD]/30' 
                    : 'bg-gray-100 dark:bg-gray-800 group-hover:bg-gray-200 dark:group-hover:bg-gray-700'
                }`}>
                  <Receipt size={20} className={isActive ? 'text-white' : ''} />
                </div>
                {!sidebarCollapsed && (
                  <span className={`font-medium ${isActive ? 'font-semibold' : ''}`}>Expenses</span>
                )}
              </>
            )}
          </NavLink>

          <NavLink
            to="/analytics"
            className={({ isActive }) =>
              `group flex items-center ${sidebarCollapsed ? 'justify-center' : 'gap-4'} px-4 py-3.5 rounded-xl transition-all duration-200 relative ${
                isActive
                  ? 'bg-gradient-to-r from-[#17B5BD]/15 to-[#0d9488]/15 text-[#17B5BD] shadow-sm shadow-[#17B5BD]/10'
                  : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100/80 dark:hover:bg-gray-800/50'
              }`
            }
            title={sidebarCollapsed ? 'Analytics' : ''}
          >
            {({ isActive }) => (
              <>
                <div className={`p-2 rounded-lg transition-all ${
                  isActive 
                    ? 'bg-gradient-to-br from-[#17B5BD] to-[#0d9488] shadow-lg shadow-[#17B5BD]/30' 
                    : 'bg-gray-100 dark:bg-gray-800 group-hover:bg-gray-200 dark:group-hover:bg-gray-700'
                }`}>
                  <TrendingUp size={20} className={isActive ? 'text-white' : ''} />
                </div>
                {!sidebarCollapsed && (
                  <span className={`font-medium ${isActive ? 'font-semibold' : ''}`}>Analytics</span>
                )}
              </>
            )}
          </NavLink>

          <NavLink
            to="/budget"
            className={({ isActive }) =>
              `group flex items-center ${sidebarCollapsed ? 'justify-center' : 'gap-4'} px-4 py-3.5 rounded-xl transition-all duration-200 relative ${
                isActive
                  ? 'bg-gradient-to-r from-[#17B5BD]/15 to-[#0d9488]/15 text-[#17B5BD] shadow-sm shadow-[#17B5BD]/10'
                  : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100/80 dark:hover:bg-gray-800/50'
              }`
            }
            title={sidebarCollapsed ? 'Budget' : ''}
          >
            {({ isActive }) => (
              <>
                <div className={`p-2 rounded-lg transition-all ${
                  isActive 
                    ? 'bg-gradient-to-br from-[#17B5BD] to-[#0d9488] shadow-lg shadow-[#17B5BD]/30' 
                    : 'bg-gray-100 dark:bg-gray-800 group-hover:bg-gray-200 dark:group-hover:bg-gray-700'
                }`}>
                  <Target size={20} className={isActive ? 'text-white' : ''} />
                </div>
                {!sidebarCollapsed && (
                  <span className={`font-medium ${isActive ? 'font-semibold' : ''}`}>Budget</span>
                )}
              </>
            )}
          </NavLink>

          {/* Menu Items (Settings, Help, etc) - Now visible when expanded */}
          {!sidebarCollapsed && (
            <div className="pt-4 mt-4 border-t border-gray-200/50 dark:border-gray-800/50 space-y-1">
              {/* Try Zeno Pro - Compact Version */}
              <div className="mb-2 p-3 bg-gradient-to-r from-yellow-50 to-orange-50 dark:from-yellow-900/20 dark:to-orange-900/20 rounded-xl border border-yellow-200 dark:border-yellow-800">
                <div className="flex items-center gap-2 mb-2">
                  <div className="p-1.5 bg-gradient-to-br from-yellow-400 to-orange-500 rounded-lg flex-shrink-0">
                    <Zap size={16} className="text-white" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-semibold text-gray-900 dark:text-white">Try Zeno Pro 💫</p>
                  </div>
                </div>
                <button className="w-full py-1.5 bg-gradient-to-r from-yellow-400 to-orange-500 text-white text-xs font-semibold rounded-lg hover:shadow-lg hover:scale-[1.02] active:scale-[0.98] transition-all">
                  Upgrade Now
                </button>
              </div>

              {/* Menu Items */}
              <button className="w-full flex items-center gap-3 px-3 py-2 text-gray-700 dark:text-gray-300 hover:bg-gray-100/80 dark:hover:bg-gray-800/50 rounded-lg transition-all duration-200 text-left active:scale-[0.97] group">
                <div className="p-1.5 rounded-lg bg-gray-100 dark:bg-gray-800 group-hover:bg-gray-200 dark:group-hover:bg-gray-700 transition-all">
                  <Users size={16} />
                </div>
                <span className="text-sm font-medium">Invite your team</span>
              </button>

              <button className="w-full flex items-center gap-3 px-3 py-2 text-gray-700 dark:text-gray-300 hover:bg-gray-100/80 dark:hover:bg-gray-800/50 rounded-lg transition-all duration-200 text-left active:scale-[0.97] group">
                <div className="p-1.5 rounded-lg bg-gray-100 dark:bg-gray-800 group-hover:bg-gray-200 dark:group-hover:bg-gray-700 transition-all">
                  <Gift size={16} />
                </div>
                <span className="text-sm font-medium">Get a free month</span>
              </button>

              <NavLink
                to="/settings"
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2 rounded-lg transition-all duration-200 active:scale-[0.97] ${
                    isActive
                      ? 'bg-gradient-to-r from-[#17B5BD]/15 to-[#0d9488]/15 text-[#17B5BD] shadow-sm'
                      : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100/80 dark:hover:bg-gray-800/50'
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    <div className={`p-1.5 rounded-lg transition-all ${
                      isActive 
                        ? 'bg-gradient-to-br from-[#17B5BD] to-[#0d9488] shadow-md' 
                        : 'bg-gray-100 dark:bg-gray-800'
                    }`}>
                      <Settings size={16} className={isActive ? 'text-white' : ''} />
                    </div>
                    <span className={`text-sm ${isActive ? 'font-semibold' : 'font-medium'}`}>Settings</span>
                  </>
                )}
              </NavLink>

              <button className="w-full flex items-center gap-3 px-3 py-2 text-gray-700 dark:text-gray-300 hover:bg-gray-100/80 dark:hover:bg-gray-800/50 rounded-lg transition-all duration-200 text-left active:scale-[0.97] group">
                <div className="p-1.5 rounded-lg bg-gray-100 dark:bg-gray-800 group-hover:bg-gray-200 dark:group-hover:bg-gray-700 transition-all">
                  <HelpCircle size={16} />
                </div>
                <span className="text-sm font-medium">Help</span>
              </button>
            </div>
          )}
        </nav>

        {/* User Section - Modern with Dark Mode Toggle and Sidebar Toggle */}
        <div className="absolute bottom-0 left-0 right-0 p-4 border-t border-gray-200/50 dark:border-gray-800/50 bg-white/50 dark:bg-gray-900/50 backdrop-blur-xl">
          <div 
            className={`flex items-center ${sidebarCollapsed ? 'justify-center flex-col gap-3' : 'justify-between'} p-3 rounded-xl hover:bg-gray-100/80 dark:hover:bg-gray-800/50 transition-all cursor-pointer group`}
          >
            {/* Profile Avatar */}
            <div 
              onClick={() => navigate('/settings')}
              className={`flex items-center gap-3 ${sidebarCollapsed ? '' : 'flex-1'}`}
            >
              <div className="w-11 h-11 bg-gradient-to-br from-[#17B5BD] to-[#0d9488] rounded-xl flex items-center justify-center font-semibold text-white text-sm shadow-lg shadow-[#17B5BD]/20 group-hover:shadow-xl group-hover:shadow-[#17B5BD]/30 transition-all flex-shrink-0">
                {userInitials}
              </div>
              {!sidebarCollapsed && (
                <div className="overflow-hidden">
                  <p className="text-sm font-semibold text-gray-900 dark:text-white truncate">
                    {userName}
                  </p>
                  <p className="text-xs text-gray-500 dark:text-gray-400 truncate font-body">
                    {userEmail}
                  </p>
                </div>
              )}
            </div>
            
            {/* Controls: Sidebar Toggle + Dark Mode Toggle */}
            <div className={`flex ${sidebarCollapsed ? 'flex-col' : 'flex-row'} items-center gap-2`}>
              {/* Sidebar Toggle Button */}
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setSidebarCollapsed(!sidebarCollapsed);
                }}
                className="p-2 text-gray-600 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-700 rounded-lg transition-all"
                title={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              >
                <Menu size={18} />
              </button>
              
              {/* Dark Mode Toggle */}
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  toggleDarkMode();
                }}
                className="p-2 text-gray-600 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-700 rounded-lg transition-all"
                title={darkMode ? 'Light Mode' : 'Dark Mode'}
              >
                {darkMode ? <Sun size={18} /> : <Moon size={18} />}
              </button>
            </div>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className={`min-h-screen bg-gradient-to-br from-gray-50 via-gray-50 to-gray-100 dark:from-gray-950 dark:via-gray-950 dark:to-gray-900 transition-all duration-300 ${
        sidebarCollapsed ? 'ml-20' : 'ml-72'
      }`}>
        {/* Page Content */}
        <div className="p-8">
          <Outlet />
        </div>
      </main>
    </div>
  );
}