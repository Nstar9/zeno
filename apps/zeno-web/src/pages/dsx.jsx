import { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { 
  TrendingUp, 
  TrendingDown,
  Calendar, 
  DollarSign, 
  ArrowUp, 
  Upload, 
  Plus,
  Zap,
  Target,
  AlertTriangle,
  CheckCircle,
  Flame,
  Award,
  Clock,
  ArrowRight,
  Sparkles,
  Brain,
  CreditCard,
  ShoppingBag,
  Coffee,
  Plane,
  Laptop,
  UtensilsCrossed,
  Briefcase,
  BarChart3,
  PieChart,
  Download
} from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, ResponsiveContainer, Tooltip, Line, LineChart } from 'recharts';
import api from '../services/api';
import EmptyState from '../components/EmptyState';

export default function Dashboard() {
  const navigate = useNavigate();
  const [stats, setStats] = useState({
    totalReceipts: 0,
    totalAmount: 0,
    monthlyAmount: 0,
    averageAmount: 0,
    highestTransaction: { amount: 0, vendor: 'N/A' }
  });
  const [recentReceipts, setRecentReceipts] = useState([]);
  const [budgets, setBudgets] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchDashboardData();
  }, []);

  const fetchDashboardData = async () => {
    try {
      setLoading(true);
      const [statsRes, receiptsRes, budgetsRes] = await Promise.all([
        api.get('/stats/summary'),
        api.get('/receipts/?limit=5'),
        api.get('/budgets/')
      ]);
      
      setStats(statsRes.data);
      setRecentReceipts(receiptsRes.data.receipts || []);
      setBudgets(Array.isArray(budgetsRes.data) ? budgetsRes.data : []);
    } catch (error) {
      console.error('Error fetching dashboard data:', error);
    } finally {
      setLoading(false);
    }
  };

  const formatCurrency = (amount) => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD'
    }).format(amount || 0);
  };

  const formatDate = (dateString) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric'
    });
  };

  // Calculate spending by category
  const getSpendingByCategory = () => {
    const categoryTotals = {};
    recentReceipts.forEach(receipt => {
      const cat = receipt.category || 'Other';
      categoryTotals[cat] = (categoryTotals[cat] || 0) + parseFloat(receipt.amount || 0);
    });
    
    return Object.entries(categoryTotals)
      .map(([name, amount]) => ({ name, amount }))
      .sort((a, b) => b.amount - a.amount)
      .slice(0, 5);
  };

  // Generate daily spending for the week
  const getWeeklySpending = () => {
    const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
    const today = new Date().getDay();
    
    // Generate mock data - in real app, calculate from actual receipts
    return days.map((day, index) => ({
      day,
      amount: Math.random() * 300 + 50,
      isToday: index === today
    }));
  };

  // Calculate budget health
  const getBudgetHealth = () => {
    if (budgets.length === 0) return { status: 'none', percentage: 0 };
    
    const totalBudget = budgets.reduce((sum, b) => sum + parseFloat(b.amount || 0), 0);
    const totalSpent = budgets.reduce((sum, b) => sum + parseFloat(b.spent || 0), 0);
    const percentage = totalBudget > 0 ? (totalSpent / totalBudget) * 100 : 0;
    
    if (percentage >= 100) return { status: 'critical', percentage };
    if (percentage >= 80) return { status: 'warning', percentage };
    if (percentage >= 50) return { status: 'good', percentage };
    return { status: 'excellent', percentage };
  };

  // Generate AI insights
  const generateInsights = () => {
    const insights = [];
    const budgetHealth = getBudgetHealth();
    
    // Budget-based insights
    if (budgetHealth.status === 'critical') {
      insights.push({
        type: 'alert',
        icon: AlertTriangle,
        color: 'red',
        title: 'Budget Alert',
        message: 'You\'ve exceeded your budget limits this month',
        action: 'Review budgets',
        link: '/budget'
      });
    } else if (budgetHealth.status === 'warning') {
      insights.push({
        type: 'warning',
        icon: Zap,
        color: 'yellow',
        title: 'Approaching Limit',
        message: `You're at ${budgetHealth.percentage.toFixed(0)}% of your monthly budget`,
        action: 'View breakdown',
        link: '/budget'
      });
    } else if (budgetHealth.status === 'excellent') {
      insights.push({
        type: 'positive',
        icon: CheckCircle,
        color: 'teal',
        title: 'Great Job!',
        message: `You're ${(100 - budgetHealth.percentage).toFixed(0)}% under budget this month`,
        action: 'Keep it up!',
        link: '/budget'
      });
    }

    // Spending velocity insight
    const avgDaily = stats.monthlyAmount / new Date().getDate();
    const daysLeft = new Date(new Date().getFullYear(), new Date().getMonth() + 1, 0).getDate() - new Date().getDate();
    const projected = stats.monthlyAmount + (avgDaily * daysLeft);
    
    if (projected > stats.monthlyAmount * 1.3) {
      insights.push({
        type: 'alert',
        icon: TrendingUp,
        color: 'orange',
        title: 'High Spending Rate',
        message: `At current pace, you'll spend ${formatCurrency(projected)} this month`,
        action: 'Slow down',
        link: '/analytics'
      });
    }

    // Category insight
    const topCategories = getSpendingByCategory();
    if (topCategories.length > 0) {
      insights.push({
        type: 'info',
        icon: Brain,
        color: 'teal',
        title: 'Spending Pattern',
        message: `${topCategories[0].name} is your top expense at ${formatCurrency(topCategories[0].amount)}`,
        action: 'Analyze',
        link: '/analytics'
      });
    }

    // Default insight if none
    if (insights.length === 0) {
      insights.push({
        type: 'info',
        icon: Sparkles,
        color: 'teal',
        title: 'Looking Good',
        message: 'Your finances are on track. Keep uploading receipts!',
        action: 'Upload receipt',
        link: '/expenses'
      });
    }

    return insights;
  };

  const categorySpending = getSpendingByCategory();
  const weeklyData = getWeeklySpending();
  const insights = generateInsights();
  const budgetHealth = getBudgetHealth();

  // Category icons mapping
  const getCategoryIcon = (category) => {
    const iconMap = {
      'Travel': Plane,
      'Software': Laptop,
      'Software & Subscriptions': Laptop,
      'Meals & Entertainment': UtensilsCrossed,
      'Office Supplies': Briefcase,
      'Marketing': Sparkles,
      'Utilities': Zap,
      'Professional Services': Briefcase,
      'Other': ShoppingBag,
      'Food': Coffee
    };
    return iconMap[category] || ShoppingBag;
  };

  const getCategoryColor = (category) => {
    const colorMap = {
      'Travel': 'from-purple-500 to-purple-600',
      'Software': 'from-blue-500 to-blue-600',
      'Software & Subscriptions': 'from-blue-500 to-blue-600',
      'Meals & Entertainment': 'from-orange-500 to-orange-600',
      'Office Supplies': 'from-green-500 to-green-600',
      'Marketing': 'from-pink-500 to-pink-600',
      'Utilities': 'from-yellow-500 to-yellow-600',
      'Professional Services': 'from-indigo-500 to-indigo-600',
      'Other': 'from-gray-500 to-gray-600'
    };
    return colorMap[category] || 'from-gray-500 to-gray-600';
  };

  if (loading) {
    return (
      <div className="animate-pulse space-y-6">
        <div className="h-32 bg-gray-200 dark:bg-gray-800 rounded-2xl"></div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {[1, 2, 3, 4].map(i => (
            <div key={i} className="h-32 bg-gray-200 dark:bg-gray-800 rounded-2xl"></div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-4xl font-bold text-gray-900 dark:text-white mb-2">
          Welcome Back! 👋
        </h1>
        <p className="text-gray-600 dark:text-gray-400 text-lg">
          Here's your financial snapshot for today
        </p>
      </div>

      {/* AI Insights Banner - TOP PRIORITY */}
      <div className="relative overflow-hidden">
        {insights.map((insight, index) => {
          const InsightIcon = insight.icon;
          return (
            <div
              key={index}
              className={`bg-gradient-to-r ${
                insight.color === 'red' ? 'from-red-500 to-rose-600' :
                insight.color === 'yellow' ? 'from-yellow-500 to-orange-600' :
                insight.color === 'teal' ? 'from-[#17B5BD] to-[#0d9488]' :
                insight.color === 'orange' ? 'from-orange-500 to-red-600' :
                'from-[#17B5BD] to-[#0d9488]'
              } rounded-2xl p-6 text-white shadow-2xl hover:shadow-3xl transition-all mb-4`}
            >
              <div className="flex items-start gap-4">
                <div className="p-3 bg-white/20 rounded-xl backdrop-blur-sm">
                  <InsightIcon size={28} />
                </div>
                <div className="flex-1">
                  <div className="flex items-start justify-between mb-2">
                    <div>
                      <div className="flex items-center gap-2 mb-1">
                        <Brain size={16} className="opacity-80" />
                        <span className="text-xs font-semibold uppercase tracking-wide opacity-90">
                          AI Insight
                        </span>
                      </div>
                      <h3 className="text-2xl font-bold mb-1">
                        {insight.title}
                      </h3>
                      <p className="text-lg opacity-90">
                        {insight.message}
                      </p>
                    </div>
                  </div>
                  <button
                    onClick={() => navigate(insight.link)}
                    className="mt-4 px-5 py-2.5 bg-white/20 hover:bg-white/30 backdrop-blur-sm rounded-xl font-semibold transition-all flex items-center gap-2 group"
                  >
                    {insight.action}
                    <ArrowRight size={16} className="group-hover:translate-x-1 transition-transform" />
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Top Row: Budget & Monthly Spending */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Monthly Spending Card */}
        <div className="bg-gradient-to-br from-[#17B5BD] to-[#0d9488] rounded-2xl p-8 shadow-lg hover:shadow-xl transition-all text-white">
          <div className="flex items-center justify-between mb-6">
            <div className="p-4 bg-white/20 rounded-2xl backdrop-blur-sm">
              <DollarSign size={32} />
            </div>
            <div className="text-right">
              <p className="text-sm opacity-90 mb-1">This Month</p>
              <p className="text-xs opacity-75">{new Date().toLocaleDateString('en-US', { month: 'long', year: 'numeric' })}</p>
            </div>
          </div>
          <p className="text-5xl font-bold mb-4">
            {formatCurrency(stats.monthlyAmount)}
          </p>
          <div className="flex items-center gap-2 text-sm">
            <TrendingUp size={16} />
            <span>+8.2% vs last month</span>
          </div>
          <div className="mt-4 pt-4 border-t border-white/20">
            <div className="flex justify-between text-sm">
              <span className="opacity-90">Avg per day</span>
              <span className="font-semibold">{formatCurrency(stats.monthlyAmount / new Date().getDate())}</span>
            </div>
          </div>
        </div>

        {/* Budget Health Card */}
        <div className={`bg-gradient-to-br ${
          budgetHealth.status === 'critical' ? 'from-red-500 to-rose-600' :
          budgetHealth.status === 'warning' ? 'from-yellow-500 to-orange-600' :
          budgetHealth.status === 'excellent' ? 'from-emerald-500 to-green-600' :
          budgetHealth.status === 'good' ? 'from-[#17B5BD] to-[#0d9488]' :
          'from-gray-500 to-gray-600'
        } rounded-2xl p-8 shadow-lg hover:shadow-xl transition-all text-white`}>
          <div className="flex items-center justify-between mb-6">
            <div className="p-4 bg-white/20 rounded-2xl backdrop-blur-sm">
              <Target size={32} />
            </div>
            <div className="text-right">
              <p className="text-sm opacity-90 mb-1">Budget Status</p>
              <p className="text-xs opacity-75">
                {budgetHealth.status !== 'none' ? `${budgetHealth.percentage.toFixed(0)}% used` : 'No budget set'}
              </p>
            </div>
          </div>
          <p className="text-5xl font-bold mb-4">
            {budgetHealth.status === 'none' ? 'Not Set' :
             budgetHealth.status === 'critical' ? 'Over Budget!' :
             budgetHealth.status === 'warning' ? 'Warning' :
             budgetHealth.status === 'good' ? 'On Track' :
             'Excellent!'}
          </p>
          <div className="flex items-center gap-2 text-sm">
            {budgetHealth.status === 'excellent' && <CheckCircle size={16} />}
            {budgetHealth.status === 'warning' && <AlertTriangle size={16} />}
            {budgetHealth.status === 'critical' && <AlertTriangle size={16} />}
            <span>
              {budgetHealth.status === 'none' ? 'Set budgets to start tracking' :
               budgetHealth.status === 'critical' ? 'Time to review your spending' :
               budgetHealth.status === 'warning' ? 'Watch your spending closely' :
               budgetHealth.status === 'excellent' ? `${(100 - budgetHealth.percentage).toFixed(0)}% budget remaining` :
               'You\'re doing great!'}
            </span>
          </div>
          <div className="mt-4 pt-4 border-t border-white/20">
            <Link to="/budget" className="flex items-center justify-between text-sm hover:opacity-80 transition-opacity">
              <span>Manage budgets</span>
              <ArrowRight size={16} />
            </Link>
          </div>
        </div>
      </div>

      {/* Spending Matrix */}
      <div className="bg-white dark:bg-gray-800 rounded-2xl p-6 shadow-lg border border-gray-200 dark:border-gray-700">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-xl font-bold text-gray-900 dark:text-white flex items-center gap-2">
            <BarChart3 className="text-[#17B5BD]" size={24} />
            Quick Stats
          </h2>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="text-center p-4 bg-gray-50 dark:bg-gray-700/50 rounded-xl">
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-1">Total Expenses</p>
            <p className="text-2xl font-bold text-gray-900 dark:text-white">{stats.totalReceipts}</p>
          </div>
          <div className="text-center p-4 bg-gray-50 dark:bg-gray-700/50 rounded-xl">
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-1">All Time</p>
            <p className="text-2xl font-bold text-gray-900 dark:text-white">{formatCurrency(stats.totalAmount)}</p>
          </div>
          <div className="text-center p-4 bg-gray-50 dark:bg-gray-700/50 rounded-xl">
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-1">Avg Transaction</p>
            <p className="text-2xl font-bold text-gray-900 dark:text-white">{formatCurrency(stats.averageAmount)}</p>
          </div>
          <div className="text-center p-4 bg-gray-50 dark:bg-gray-700/50 rounded-xl">
            <p className="text-sm text-gray-600 dark:text-gray-400 mb-1">Highest</p>
            <p className="text-2xl font-bold text-gray-900 dark:text-white">{formatCurrency(stats.highestTransaction.amount)}</p>
            <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">{stats.highestTransaction.vendor}</p>
          </div>
        </div>
      </div>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Spending by Category - 2 columns */}
        <div className="lg:col-span-2 bg-white dark:bg-gray-800 rounded-2xl p-6 shadow-lg border border-gray-200 dark:border-gray-700">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-xl font-bold text-gray-900 dark:text-white flex items-center gap-2">
              <PieChart className="text-[#17B5BD]" size={24} />
              Spending by Category
            </h2>
            <Link to="/analytics" className="text-[#17B5BD] hover:text-[#0d9488] font-medium text-sm flex items-center gap-1">
              View All
              <ArrowRight size={16} />
            </Link>
          </div>

          {categorySpending.length === 0 ? (
            <div className="py-12 text-center">
              <PieChart className="mx-auto mb-3 text-gray-400" size={48} />
              <p className="text-gray-500 dark:text-gray-400">No spending data yet</p>
            </div>
          ) : (
            <div className="space-y-4">
              {categorySpending.map((cat, index) => {
                const IconComponent = getCategoryIcon(cat.name);
                const colorClass = getCategoryColor(cat.name);
                const percentage = (cat.amount / stats.totalAmount) * 100;
                
                return (
                  <div key={index} className="group">
                    <div className="flex items-center gap-4 mb-2">
                      <div className={`w-12 h-12 bg-gradient-to-br ${colorClass} rounded-xl flex items-center justify-center shadow-lg flex-shrink-0`}>
                        <IconComponent className="text-white" size={24} />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center justify-between mb-1">
                          <span className="font-semibold text-gray-900 dark:text-white">
                            {cat.name}
                          </span>
                          <span className="font-bold text-gray-900 dark:text-white">
                            {formatCurrency(cat.amount)}
                          </span>
                        </div>
                        <div className="flex items-center gap-3">
                          <div className="flex-1 bg-gray-200 dark:bg-gray-700 rounded-full h-2 overflow-hidden">
                            <div 
                              className={`h-2 rounded-full bg-gradient-to-r ${colorClass} transition-all duration-500`}
                              style={{ width: `${percentage}%` }}
                            />
                          </div>
                          <span className="text-sm font-semibold text-gray-600 dark:text-gray-400 min-w-[3rem] text-right">
                            {percentage.toFixed(0)}%
                          </span>
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Quick Stats - 1 column */}
        <div className="space-y-6">
          {/* Streak Counter */}
          <div className="bg-gradient-to-br from-[#17B5BD] to-[#0d9488] rounded-2xl p-6 shadow-lg text-white">
            <div className="flex items-center gap-3 mb-4">
              <div className="p-3 bg-white/20 rounded-xl">
                <Flame size={24} />
              </div>
              <div>
                <p className="text-sm opacity-90">Tracking Streak</p>
                <p className="text-3xl font-bold">7 Days</p>
              </div>
            </div>
            <p className="text-sm opacity-90">
              Keep it up! You're building great habits 🎉
            </p>
          </div>

          {/* This Week Summary */}
          <div className="bg-white dark:bg-gray-800 rounded-2xl p-6 shadow-lg border border-gray-200 dark:border-gray-700">
            <h3 className="text-lg font-bold text-gray-900 dark:text-white mb-4 flex items-center gap-2">
              <BarChart3 className="text-[#17B5BD]" size={20} />
              This Week
            </h3>
            <ResponsiveContainer width="100%" height={120}>
              <BarChart data={weeklyData}>
                <Bar 
                  dataKey="amount" 
                  fill="#17B5BD" 
                  radius={[8, 8, 0, 0]}
                />
                <XAxis 
                  dataKey="day" 
                  tick={{ fill: '#9CA3AF', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
              </BarChart>
            </ResponsiveContainer>
            <div className="mt-4 pt-4 border-t border-gray-200 dark:border-gray-700">
              <div className="flex items-center justify-between text-sm">
                <span className="text-gray-600 dark:text-gray-400">Weekly Total</span>
                <span className="font-bold text-gray-900 dark:text-white">
                  {formatCurrency(weeklyData.reduce((sum, d) => sum + d.amount, 0))}
                </span>
              </div>
            </div>
          </div>

          {/* Achievement Badge */}
          <div className="bg-gradient-to-br from-yellow-500 to-orange-600 rounded-2xl p-6 shadow-lg text-white">
            <div className="flex items-center gap-3">
              <Award size={32} />
              <div>
                <p className="font-bold text-lg">Budget Master</p>
                <p className="text-sm opacity-90">Under budget 3 months in a row!</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Recent Transactions - Improved */}
      <div className="bg-white dark:bg-gray-800 rounded-2xl shadow-lg border border-gray-200 dark:border-gray-700">
        <div className="p-6 border-b border-gray-200 dark:border-gray-700">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-bold text-gray-900 dark:text-white flex items-center gap-2">
              <Clock className="text-[#17B5BD]" size={24} />
              Recent Activity
            </h2>
            <Link 
              to="/expenses"
              className="text-[#17B5BD] hover:text-[#0d9488] font-medium text-sm flex items-center gap-1 transition-colors"
            >
              View all
              <ArrowRight size={16} />
            </Link>
          </div>
        </div>

        {recentReceipts.length === 0 ? (
          <div className="p-12">
            <EmptyState 
              title="No expenses yet"
              description="Upload your first receipt to get started with smart expense tracking"
            />
          </div>
        ) : (
          <div className="divide-y divide-gray-200 dark:border-gray-700">
            {recentReceipts.map((receipt) => {
              const IconComponent = getCategoryIcon(receipt.category);
              const colorClass = getCategoryColor(receipt.category);
              
              return (
                <div 
                  key={receipt.id}
                  className="p-6 hover:bg-gray-50 dark:hover:bg-gray-700/30 transition-colors cursor-pointer group"
                  onClick={() => navigate('/expenses')}
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-4">
                      {/* Category Icon */}
                      <div className={`w-14 h-14 bg-gradient-to-br ${colorClass} rounded-xl flex items-center justify-center shadow-lg group-hover:scale-110 transition-transform`}>
                        <IconComponent className="text-white" size={28} />
                      </div>
                      {/* Details */}
                      <div>
                        <p className="font-bold text-gray-900 dark:text-white text-lg mb-1">
                          {receipt.vendor_name}
                        </p>
                        <div className="flex items-center gap-3 text-sm text-gray-500 dark:text-gray-400">
                          <span className="flex items-center gap-1">
                            <Calendar size={14} />
                            {formatDate(receipt.transaction_date)}
                          </span>
                          <span>•</span>
                          <span className="font-medium">{receipt.category}</span>
                        </div>
                      </div>
                    </div>
                    {/* Amount */}
                    <div className="text-right">
                      <p className="text-2xl font-bold text-gray-900 dark:text-white">
                        {formatCurrency(receipt.amount)}
                      </p>
                      <CreditCard className="text-gray-400 ml-auto mt-1" size={16} />
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Smart Quick Actions - Bottom */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <button 
          onClick={() => navigate('/expenses')}
          className="group bg-white dark:bg-gray-800 border-2 border-dashed border-gray-300 dark:border-gray-700 rounded-2xl p-8 hover:border-[#17B5BD] hover:bg-gradient-to-br hover:from-[#17B5BD]/5 hover:to-transparent transition-all"
        >
          <div className="flex items-center gap-4">
            <div className="p-4 bg-gradient-to-br from-[#17B5BD]/10 to-[#0d9488]/10 rounded-2xl group-hover:from-[#17B5BD]/20 group-hover:to-[#0d9488]/20 group-hover:shadow-xl group-hover:shadow-[#17B5BD]/20 transition-all">
              <Upload className="text-[#17B5BD]" size={32} />
            </div>
            <div className="text-left">
              <p className="font-bold text-lg text-gray-900 dark:text-white mb-1">
                Upload Receipt
              </p>
              <p className="text-sm text-gray-500 dark:text-gray-400">
                AI extracts data automatically
              </p>
            </div>
            <ArrowRight className="ml-auto text-gray-400 group-hover:text-[#17B5BD] group-hover:translate-x-2 transition-all" size={24} />
          </div>
        </button>

        <button 
          onClick={() => navigate('/budget')}
          className="group bg-white dark:bg-gray-800 border-2 border-dashed border-gray-300 dark:border-gray-700 rounded-2xl p-8 hover:border-[#17B5BD] hover:bg-gradient-to-br hover:from-[#17B5BD]/5 hover:to-transparent transition-all"
        >
          <div className="flex items-center gap-4">
            <div className="p-4 bg-gradient-to-br from-purple-500/10 to-purple-600/10 rounded-2xl group-hover:from-purple-500/20 group-hover:to-purple-600/20 group-hover:shadow-xl group-hover:shadow-purple-500/20 transition-all">
              <Target className="text-purple-600 dark:text-purple-400" size={32} />
            </div>
            <div className="text-left">
              <p className="font-bold text-lg text-gray-900 dark:text-white mb-1">
                Review Budgets
              </p>
              <p className="text-sm text-gray-500 dark:text-gray-400">
                Check your spending limits
              </p>
            </div>
            <ArrowRight className="ml-auto text-gray-400 group-hover:text-purple-600 group-hover:translate-x-2 transition-all" size={24} />
          </div>
        </button>

        <button 
          onClick={() => navigate('/analytics')}
          className="group bg-white dark:bg-gray-800 border-2 border-dashed border-gray-300 dark:border-gray-700 rounded-2xl p-8 hover:border-[#17B5BD] hover:bg-gradient-to-br hover:from-[#17B5BD]/5 hover:to-transparent transition-all"
        >
          <div className="flex items-center gap-4">
            <div className="p-4 bg-gradient-to-br from-[#17B5BD]/10 to-[#0d9488]/10 rounded-2xl group-hover:from-[#17B5BD]/20 group-hover:to-[#0d9488]/20 group-hover:shadow-xl group-hover:shadow-[#17B5BD]/20 transition-all">
              <Download className="text-[#17B5BD]" size={32} />
            </div>
            <div className="text-left">
              <p className="font-bold text-lg text-gray-900 dark:text-white mb-1">
                Export Reports
              </p>
              <p className="text-sm text-gray-500 dark:text-gray-400">
                Download PDF, Excel, or CSV
              </p>
            </div>
            <ArrowRight className="ml-auto text-gray-400 group-hover:text-[#17B5BD] group-hover:translate-x-2 transition-all" size={24} />
          </div>
        </button>
      </div>
    </div>
  );
}