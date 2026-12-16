import { useState } from 'react';
import { Outlet, NavLink, useNavigate } from 'react-router-dom';
import { getUser, logout } from '../utils/auth';
import { 
  LayoutDashboard, 
  Receipt, 
  TrendingUp, 
  Target, 
  Settings,
  LogOut,
  Moon,
  Sun,
  Plus,
  Upload
} from 'lucide-react';

export default function Layout() {
  const [darkMode, setDarkMode] = useState(false);
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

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
      {/* Modern Sidebar - Apple TV Style */}
      <aside className="fixed left-0 top-0 h-screen w-72 bg-white/80 dark:bg-gray-900/95 backdrop-blur-2xl border-r border-gray-200/50 dark:border-gray-800/50 z-30">
        {/* Logo - YOUR DIAMOND DESIGN */}
        <div className="p-6 border-b border-gray-200/50 dark:border-gray-800/50">
          <div className="flex items-center gap-3">
            {/* Your Diamond Logo */}
            <div className="relative w-12 h-12">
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
        </div>

        {/* Navigation - Apple TV Style */}
        <nav className="p-4 space-y-1">
          <NavLink
            to="/dashboard"
            className={({ isActive }) =>
              `group flex items-center gap-4 px-4 py-3.5 rounded-xl transition-all duration-200 ${
                isActive
                  ? 'bg-gradient-to-r from-[#17B5BD]/15 to-[#0d9488]/15 text-[#17B5BD] shadow-sm shadow-[#17B5BD]/10'
                  : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100/80 dark:hover:bg-gray-800/50'
              }`
            }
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
                <span className={`font-medium ${isActive ? 'font-semibold' : ''}`}>Dashboard</span>
              </>
            )}
          </NavLink>

          <NavLink
            to="/expenses"
            className={({ isActive }) =>
              `group flex items-center gap-4 px-4 py-3.5 rounded-xl transition-all duration-200 ${
                isActive
                  ? 'bg-gradient-to-r from-[#17B5BD]/15 to-[#0d9488]/15 text-[#17B5BD] shadow-sm shadow-[#17B5BD]/10'
                  : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100/80 dark:hover:bg-gray-800/50'
              }`
            }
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
                <span className={`font-medium ${isActive ? 'font-semibold' : ''}`}>Expenses</span>
              </>
            )}
          </NavLink>

          <NavLink
            to="/analytics"
            className={({ isActive }) =>
              `group flex items-center gap-4 px-4 py-3.5 rounded-xl transition-all duration-200 ${
                isActive
                  ? 'bg-gradient-to-r from-[#17B5BD]/15 to-[#0d9488]/15 text-[#17B5BD] shadow-sm shadow-[#17B5BD]/10'
                  : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100/80 dark:hover:bg-gray-800/50'
              }`
            }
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
                <span className={`font-medium ${isActive ? 'font-semibold' : ''}`}>Analytics</span>
              </>
            )}
          </NavLink>

          <NavLink
            to="/budget"
            className={({ isActive }) =>
              `group flex items-center gap-4 px-4 py-3.5 rounded-xl transition-all duration-200 ${
                isActive
                  ? 'bg-gradient-to-r from-[#17B5BD]/15 to-[#0d9488]/15 text-[#17B5BD] shadow-sm shadow-[#17B5BD]/10'
                  : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100/80 dark:hover:bg-gray-800/50'
              }`
            }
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
                <span className={`font-medium ${isActive ? 'font-semibold' : ''}`}>Budget</span>
              </>
            )}
          </NavLink>

          <NavLink
            to="/settings"
            className={({ isActive }) =>
              `group flex items-center gap-4 px-4 py-3.5 rounded-xl transition-all duration-200 ${
                isActive
                  ? 'bg-gradient-to-r from-[#17B5BD]/15 to-[#0d9488]/15 text-[#17B5BD] shadow-sm shadow-[#17B5BD]/10'
                  : 'text-gray-700 dark:text-gray-300 hover:bg-gray-100/80 dark:hover:bg-gray-800/50'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <div className={`p-2 rounded-lg transition-all ${
                  isActive 
                    ? 'bg-gradient-to-br from-[#17B5BD] to-[#0d9488] shadow-lg shadow-[#17B5BD]/30' 
                    : 'bg-gray-100 dark:bg-gray-800 group-hover:bg-gray-200 dark:group-hover:bg-gray-700'
                }`}>
                  <Settings size={20} className={isActive ? 'text-white' : ''} />
                </div>
                <span className={`font-medium ${isActive ? 'font-semibold' : ''}`}>Settings</span>
              </>
            )}
          </NavLink>
        </nav>

        {/* User Section - Modern */}
        <div className="absolute bottom-0 left-0 right-0 p-4 border-t border-gray-200/50 dark:border-gray-800/50 bg-white/50 dark:bg-gray-900/50 backdrop-blur-xl">
          <div 
            onClick={() => navigate('/settings')}
            className="flex items-center justify-between p-3 rounded-xl hover:bg-gray-100/80 dark:hover:bg-gray-800/50 transition-all cursor-pointer group active:scale-[0.98]"
          >
            <div className="flex items-center gap-3">
              <div className="w-11 h-11 bg-gradient-to-br from-[#17B5BD] to-[#0d9488] rounded-xl flex items-center justify-center font-semibold text-white text-sm shadow-lg shadow-[#17B5BD]/20 group-hover:shadow-xl group-hover:shadow-[#17B5BD]/30 transition-all">
                {userInitials}
              </div>
              <div className="overflow-hidden">
                <p className="text-sm font-semibold text-gray-900 dark:text-white truncate">
                  {userName}
                </p>
                <p className="text-xs text-gray-500 dark:text-gray-400 truncate font-body">
                  {userEmail}
                </p>
              </div>
            </div>
            <button
              onClick={(e) => {
                e.stopPropagation();
                handleLogout();
              }}
              className="p-2 text-gray-400 hover:text-red-500 dark:hover:text-red-400 transition opacity-0 group-hover:opacity-100 hover:bg-red-50 dark:hover:bg-red-950/30 rounded-lg"
              title="Logout"
            >
              <LogOut size={18} />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="ml-72 min-h-screen bg-gradient-to-br from-gray-50 via-gray-50 to-gray-100 dark:from-gray-950 dark:via-gray-950 dark:to-gray-900">
        {/* Top Bar - Frosted Glass */}
        <header className="sticky top-0 z-20 bg-white/70 dark:bg-gray-900/70 border-b border-gray-200/50 dark:border-gray-800/50 backdrop-blur-xl">
          <div className="flex items-center justify-end gap-3 px-8 py-4">
            <button
              onClick={toggleDarkMode}
              className="p-2.5 text-gray-600 dark:text-gray-300 hover:bg-gray-100/80 dark:hover:bg-gray-800/50 rounded-xl transition-all"
              title={darkMode ? 'Light Mode' : 'Dark Mode'}
            >
              {darkMode ? <Sun size={20} /> : <Moon size={20} />}
            </button>

            <button 
              onClick={() => navigate('/expenses')}
              className="flex items-center gap-2 px-5 py-2.5 border-2 border-[#17B5BD] text-[#17B5BD] rounded-xl hover:bg-[#17B5BD]/5 transition-all font-medium"
            >
              <Upload size={18} />
              <span>Upload Receipt</span>
            </button>

            <button 
              onClick={() => navigate('/expenses')}
              className="flex items-center gap-2 px-5 py-2.5 bg-gradient-to-r from-[#17B5BD] to-[#0d9488] text-white rounded-xl hover:shadow-xl hover:shadow-[#17B5BD]/30 transition-all font-medium"
            >
              <Plus size={18} />
              <span>Add Expense</span>
            </button>
          </div>
        </header>

        {/* Page Content */}
        <div className="p-8">
          <Outlet />
        </div>
      </main>
    </div>
  );
}