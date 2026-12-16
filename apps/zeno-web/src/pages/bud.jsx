import { useState, useEffect } from 'react';
import { 
  TrendingUp, 
  TrendingDown, 
  AlertTriangle,
  CheckCircle,
  Target,
  Calendar,
  DollarSign,
  Edit2,
  Trash2,
  Plus,
  PieChart,
  BarChart3,
  Lightbulb,
  ArrowRight,
  Zap,
  Shield,
  Clock,
  RefreshCw,
  Plane,
  Laptop,
  UtensilsCrossed,
  Paperclip,
  Megaphone,
  Briefcase,
  FolderOpen
} from 'lucide-react';
import { PieChart as RechartsPie, Pie, Cell, ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from 'recharts';
import AddBudgetModal from '../components/Addbudgetmodal';
import api from '../services/api';

export default function Budget() {
  const [budgets, setBudgets] = useState([]);
  const [expenses, setExpenses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showAddModal, setShowAddModal] = useState(false);
  // Show all budgets regardless of period
  const [viewMode, setViewMode] = useState('grid');

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadData = async () => {
    setLoading(true);
    await Promise.all([fetchBudgets(), fetchExpenses()]);
    setLoading(false);
  };

  const fetchBudgets = async () => {
    try {
      console.log('Fetching budgets...');
      const response = await api.get('/budgets/');
      
      // Backend returns array directly
      const budgetsData = Array.isArray(response.data) ? response.data : [];
      setBudgets(budgetsData);
      console.log('Fetched budgets:', budgetsData.length, budgetsData);
    } catch (error) {
      console.error('Error fetching budgets:', error);
      console.error('Error details:', error.response?.data);
      setBudgets([]);
    }
  };

  const fetchExpenses = async () => {
    try {
      console.log('Fetching expenses...');
      const response = await api.get('/receipts/');
      
      // Backend wraps receipts in an object: { receipts: [...] }
      setExpenses(response.data.receipts || []);
      console.log('Fetched expenses:', response.data.receipts?.length || 0);
    } catch (error) {
      console.error('Error fetching expenses:', error);
      setExpenses([]);
    }
  };

  const deleteBudget = async (id) => {
    if (!confirm('Are you sure you want to delete this budget?')) return;
    
    try {
      await api.delete(`/budgets/${id}`);
      await loadData();
    } catch (error) {
      console.error('Error deleting budget:', error);
      alert('Failed to delete budget. Please try again.');
    }
  };

  // Calculate spending per category (case-insensitive, trim whitespace)
  const calculateCategorySpending = (category) => {
    if (!category || !expenses || expenses.length === 0) return 0;
    
    const normalizedCategory = category.trim().toLowerCase();
    const spent = expenses
      .filter(exp => {
        if (!exp.category) return false;
        return exp.category.trim().toLowerCase() === normalizedCategory;
      })
      .reduce((sum, exp) => sum + parseFloat(exp.amount || 0), 0);
    
    console.log(`Spending for ${category}:`, spent);
    return spent;
  };

  // Show all budgets (no period filtering)
  const filteredBudgets = budgets;

  console.log('All budgets:', filteredBudgets);

  // Calculate totals
  const totalBudget = filteredBudgets.reduce((sum, b) => sum + parseFloat(b.amount || 0), 0);
  const totalSpent = filteredBudgets.reduce((sum, b) => {
    // Use budget.spent from backend if available, otherwise calculate
    const calculatedSpent = calculateCategorySpending(b.category);
    const spent = b.spent !== undefined ? parseFloat(b.spent) : calculatedSpent;
    return sum + spent;
  }, 0);
  const totalRemaining = totalBudget - totalSpent;
  const overallProgress = totalBudget > 0 ? (totalSpent / totalBudget) * 100 : 0;

  // Budget health status
  const getBudgetHealth = () => {
    if (overallProgress >= 100) return { status: 'critical', color: 'red', icon: AlertTriangle, message: 'Over Budget!' };
    if (overallProgress >= 80) return { status: 'warning', color: 'yellow', icon: AlertTriangle, message: 'Approaching Limit' };
    if (overallProgress >= 50) return { status: 'good', color: 'blue', icon: Target, message: 'On Track' };
    return { status: 'excellent', color: 'green', icon: CheckCircle, message: 'Great Control!' };
  };

  const health = getBudgetHealth();
  const HealthIcon = health.icon;

  // Get categories that are over budget
  const overBudgetCategories = filteredBudgets.filter(b => {
    const calculatedSpent = calculateCategorySpending(b.category);
    const spent = b.spent !== undefined ? parseFloat(b.spent) : calculatedSpent;
    return spent > parseFloat(b.amount);
  });

  // Get categories approaching limit (>80%)
  const warningCategories = filteredBudgets.filter(b => {
    const calculatedSpent = calculateCategorySpending(b.category);
    const spent = b.spent !== undefined ? parseFloat(b.spent) : calculatedSpent;
    const percentage = (spent / parseFloat(b.amount)) * 100;
    return percentage > 80 && percentage <= 100;
  });

  // Smart insights
  const generateInsights = () => {
    const insights = [];
    
    if (overBudgetCategories.length > 0) {
      insights.push({
        type: 'alert',
        icon: AlertTriangle,
        color: 'red',
        title: 'Budget Exceeded',
        message: `${overBudgetCategories.length} ${overBudgetCategories.length === 1 ? 'category is' : 'categories are'} over budget`,
        action: 'Review spending'
      });
    }

    if (warningCategories.length > 0) {
      insights.push({
        type: 'warning',
        icon: Zap,
        color: 'yellow',
        title: 'Approaching Limit',
        message: `${warningCategories.length} ${warningCategories.length === 1 ? 'category is' : 'categories are'} near their limit`,
        action: 'Reduce spending'
      });
    }

    if (totalRemaining > totalBudget * 0.3 && filteredBudgets.length > 0) {
      insights.push({
        type: 'positive',
        icon: CheckCircle,
        color: 'green',
        title: 'Excellent Control',
        message: `You have ${((totalRemaining / totalBudget) * 100).toFixed(0)}% of your budget remaining`,
        action: 'Keep it up!'
      });
    }

    if (budgets.length === 0) {
      insights.push({
        type: 'info',
        icon: Lightbulb,
        color: 'blue',
        title: 'Set Your First Budget',
        message: 'Start tracking your spending by creating category budgets',
        action: 'Add budget'
      });
    }

    // Find highest spending category
    if (filteredBudgets.length > 0) {
      const spendingByCategory = filteredBudgets.map(b => {
        const calculatedSpent = calculateCategorySpending(b.category);
        const spent = b.spent !== undefined ? parseFloat(b.spent) : calculatedSpent;
        return {
          category: b.category,
          spent: spent
        };
      });
      const highest = spendingByCategory.reduce((max, cat) => 
        cat.spent > max.spent ? cat : max
      , spendingByCategory[0]);

      if (highest.spent > 0) {
        insights.push({
          type: 'info',
          icon: TrendingUp,
          color: 'purple',
          title: 'Top Spending Category',
          message: `Most spent on ${highest.category}: $${highest.spent.toFixed(2)}`,
          action: 'View details'
        });
      }
    }

    return insights;
  };

  const insights = generateInsights();

  // Category icons - Using lucide-react icons like analytics page
  const getCategoryIcon = (category) => {
    const iconMap = {
      'Travel': Plane,
      'Software': Laptop,
      'Software & Subscriptions': Laptop,
      'Meals & Entertainment': UtensilsCrossed,
      'Office Supplies': Paperclip,
      'Marketing': Megaphone,
      'Utilities': Zap,
      'Professional Services': Briefcase,
      'Other': FolderOpen
    };
    return iconMap[category] || FolderOpen;
  };

  // Category colors - matching analytics style
  const getCategoryColor = (index) => {
    const colors = [
      { bg: 'from-purple-500 to-purple-600', light: 'bg-purple-50 dark:bg-purple-900/10', icon: 'text-purple-600 dark:text-purple-400' },
      { bg: 'from-green-500 to-green-600', light: 'bg-green-50 dark:bg-green-900/10', icon: 'text-green-600 dark:text-green-400' },
      { bg: 'from-orange-500 to-orange-600', light: 'bg-orange-50 dark:bg-orange-900/10', icon: 'text-orange-600 dark:text-orange-400' },
      { bg: 'from-blue-500 to-blue-600', light: 'bg-blue-50 dark:bg-blue-900/10', icon: 'text-blue-600 dark:text-blue-400' },
      { bg: 'from-pink-500 to-pink-600', light: 'bg-pink-50 dark:bg-pink-900/10', icon: 'text-pink-600 dark:text-pink-400' },
      { bg: 'from-yellow-500 to-yellow-600', light: 'bg-yellow-50 dark:bg-yellow-900/10', icon: 'text-yellow-600 dark:text-yellow-400' },
      { bg: 'from-indigo-500 to-indigo-600', light: 'bg-indigo-50 dark:bg-indigo-900/10', icon: 'text-indigo-600 dark:text-indigo-400' },
      { bg: 'from-gray-500 to-gray-600', light: 'bg-gray-50 dark:bg-gray-900/10', icon: 'text-gray-600 dark:text-gray-400' },
    ];
    return colors[index % colors.length];
  };

  // Chart data for spending breakdown
  const pieChartData = filteredBudgets.map(b => {
    const calculatedSpent = calculateCategorySpending(b.category);
    const spent = b.spent !== undefined ? parseFloat(b.spent) : calculatedSpent;
    return {
      name: b.category,
      value: spent > 0 ? spent : 0.01, // Small value to show in chart even if no spending
      budget: parseFloat(b.amount)
    };
  }).filter(d => d.value > 0);

  console.log('Pie chart data:', pieChartData);

  // Modern, muted colors for pie chart
  const PIE_COLORS = [
    '#17B5BD', // Primary teal
    '#6B7280', // Gray
    '#9CA3AF', // Light gray
    '#D1D5DB', // Lighter gray
    '#E5E7EB', // Very light gray
    '#94A3B8', // Slate
    '#64748B', // Darker slate
    '#475569'  // Dark slate
  ];

  // Bar chart data - Budget vs Actual
  const barChartData = filteredBudgets.map(b => {
    const calculatedSpent = calculateCategorySpending(b.category);
    const spent = b.spent !== undefined ? parseFloat(b.spent) : calculatedSpent;
    return {
      category: b.category.length > 15 ? b.category.substring(0, 15) + '...' : b.category,
      Budget: parseFloat(b.amount),
      Spent: spent
    };
  });

  // Get progress percentage
  const getProgress = (budget, spent) => {
    return budget > 0 ? (spent / budget) * 100 : 0;
  };

  // Get progress color
  const getProgressColor = (percentage) => {
    if (percentage >= 100) return 'bg-red-500';
    if (percentage >= 80) return 'bg-yellow-500';
    return 'bg-gradient-to-r from-[#17B5BD] to-[#0d9488]';
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-screen">
        <div className="w-16 h-16 border-4 border-[#17B5BD] border-t-transparent rounded-full animate-spin mb-4"></div>
        <p className="text-gray-600 dark:text-gray-400">Loading your budgets...</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 dark:from-gray-900 dark:to-gray-800 p-6">
      {/* Header */}
      <div className="mb-8">
        <div className="flex items-center justify-between mb-2">
          <div>
            <h1 className="text-4xl font-bold text-gray-900 dark:text-white mb-2">
              Budget Control Center
            </h1>
            <p className="text-gray-600 dark:text-gray-400">
              Master your finances with smart budget tracking
            </p>
          </div>
          <div className="flex gap-3">
            <button
              onClick={loadData}
              className="px-4 py-3 bg-white dark:bg-gray-800 text-gray-700 dark:text-gray-300 font-semibold rounded-xl hover:shadow-lg hover:scale-105 transition flex items-center gap-2"
              title="Refresh data"
            >
              <RefreshCw size={20} />
            </button>
            <button
              onClick={() => setShowAddModal(true)}
              className="px-6 py-3 bg-gradient-to-r from-[#17B5BD] to-[#0d9488] text-white font-semibold rounded-xl hover:shadow-xl hover:scale-105 transition flex items-center gap-2"
            >
              <Plus size={20} />
              Add Budget
            </button>
          </div>
        </div>

        {/* Debug Info */}
        <div className="mt-2 text-xs text-gray-500 dark:text-gray-400">
          Total budgets: {budgets.length} | Expenses: {expenses.length}
        </div>

      </div>


      {/* Overview Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
        {/* Total Budget */}
        <div className="bg-white dark:bg-gray-800 rounded-2xl p-6 shadow-lg hover:shadow-xl transition">
          <div className="flex items-center justify-between mb-4">
            <div className="p-3 bg-blue-100 dark:bg-blue-900/30 rounded-xl">
              <Target className="text-blue-600 dark:text-blue-400" size={24} />
            </div>
          </div>
          <p className="text-sm text-gray-600 dark:text-gray-400 mb-1">Total Budget</p>
          <p className="text-3xl font-bold text-gray-900 dark:text-white">
            ${totalBudget.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}
          </p>
        </div>

        {/* Total Spent */}
        <div className="bg-white dark:bg-gray-800 rounded-2xl p-6 shadow-lg hover:shadow-xl transition">
          <div className="flex items-center justify-between mb-4">
            <div className="p-3 bg-purple-100 dark:bg-purple-900/30 rounded-xl">
              <DollarSign className="text-purple-600 dark:text-purple-400" size={24} />
            </div>
            <TrendingUp className="text-purple-600 dark:text-purple-400" size={20} />
          </div>
          <p className="text-sm text-gray-600 dark:text-gray-400 mb-1">Total Spent</p>
          <p className="text-3xl font-bold text-gray-900 dark:text-white">
            ${totalSpent.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}
          </p>
          <div className="mt-2 flex items-center gap-2">
            <div className="flex-1 bg-gray-200 dark:bg-gray-700 rounded-full h-2">
              <div 
                className={`h-2 rounded-full transition-all ${getProgressColor(overallProgress)}`}
                style={{ width: `${Math.min(overallProgress, 100)}%` }}
              />
            </div>
            <span className="text-xs font-semibold text-gray-600 dark:text-gray-400">
              {overallProgress.toFixed(0)}%
            </span>
          </div>
        </div>

        {/* Remaining */}
        <div className="bg-white dark:bg-gray-800 rounded-2xl p-6 shadow-lg hover:shadow-xl transition">
          <div className="flex items-center justify-between mb-4">
            <div className={`p-3 ${
              totalRemaining >= 0 ? 'bg-green-100 dark:bg-green-900/30' : 'bg-red-100 dark:bg-red-900/30'
            } rounded-xl`}>
              <Shield className={totalRemaining >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'} size={24} />
            </div>
            {totalRemaining >= 0 ? (
              <CheckCircle className="text-green-600 dark:text-green-400" size={20} />
            ) : (
              <AlertTriangle className="text-red-600 dark:text-red-400" size={20} />
            )}
          </div>
          <p className="text-sm text-gray-600 dark:text-gray-400 mb-1">Remaining</p>
          <p className={`text-3xl font-bold ${
            totalRemaining >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'
          }`}>
            ${Math.abs(totalRemaining).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}
          </p>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
            {totalRemaining >= 0 ? 'Available to spend' : 'Over budget'}
          </p>
        </div>

        {/* Budget Health */}
        <div className={`bg-gradient-to-br ${
          health.color === 'green' ? 'from-[#17B5BD] to-[#0d9488]' :
          health.color === 'yellow' ? 'from-yellow-500 to-orange-600' :
          health.color === 'red' ? 'from-red-500 to-rose-600' :
          'from-[#17B5BD] to-[#0d9488]'
        } rounded-2xl p-6 shadow-lg hover:shadow-xl transition text-white`}>
          <div className="flex items-center justify-between mb-4">
            <div className="p-3 bg-white/20 rounded-xl">
              <HealthIcon size={24} />
            </div>
            <Zap size={20} />
          </div>
          <p className="text-sm opacity-90 mb-1">Budget Health</p>
          <p className="text-3xl font-bold mb-2">
            {health.message}
          </p>
          <p className="text-sm opacity-90">
            {filteredBudgets.length > 0 ? `${overallProgress.toFixed(0)}% of budget used` : 'No budgets set'}
          </p>
        </div>
      </div>

      {/* Smart Insights */}
      {insights.length > 0 && (
        <div className="mb-8">
          <h2 className="text-2xl font-bold text-gray-900 dark:text-white mb-4 flex items-center gap-2">
            <Lightbulb className="text-yellow-500" />
            Smart Insights
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {insights.map((insight, index) => {
              const InsightIcon = insight.icon;
              return (
                <div
                  key={index}
                  className={`bg-white dark:bg-gray-800 rounded-xl p-5 shadow-lg hover:shadow-xl transition border-l-4 ${
                    insight.color === 'red' ? 'border-red-500' :
                    insight.color === 'yellow' ? 'border-yellow-500' :
                    insight.color === 'green' ? 'border-green-500' :
                    insight.color === 'blue' ? 'border-blue-500' :
                    'border-purple-500'
                  }`}
                >
                  <div className="flex items-start gap-3">
                    <div className={`p-2 rounded-lg ${
                      insight.color === 'red' ? 'bg-red-100 dark:bg-red-900/30' :
                      insight.color === 'yellow' ? 'bg-yellow-100 dark:bg-yellow-900/30' :
                      insight.color === 'green' ? 'bg-green-100 dark:bg-green-900/30' :
                      insight.color === 'blue' ? 'bg-blue-100 dark:bg-blue-900/30' :
                      'bg-purple-100 dark:bg-purple-900/30'
                    }`}>
                      <InsightIcon className={
                        insight.color === 'red' ? 'text-red-600 dark:text-red-400' :
                        insight.color === 'yellow' ? 'text-yellow-600 dark:text-yellow-400' :
                        insight.color === 'green' ? 'text-green-600 dark:text-green-400' :
                        insight.color === 'blue' ? 'text-blue-600 dark:text-blue-400' :
                        'text-purple-600 dark:text-purple-400'
                      } size={20} />
                    </div>
                    <div className="flex-1">
                      <h3 className="font-semibold text-gray-900 dark:text-white mb-1">
                        {insight.title}
                      </h3>
                      <p className="text-sm text-gray-600 dark:text-gray-400 mb-2">
                        {insight.message}
                      </p>
                      <button className={`text-sm font-semibold flex items-center gap-1 ${
                        insight.color === 'red' ? 'text-red-600 dark:text-red-400' :
                        insight.color === 'yellow' ? 'text-yellow-600 dark:text-yellow-400' :
                        insight.color === 'green' ? 'text-green-600 dark:text-green-400' :
                        insight.color === 'blue' ? 'text-blue-600 dark:text-blue-400' :
                        'text-purple-600 dark:text-purple-400'
                      } hover:gap-2 transition-all`}>
                        {insight.action}
                        <ArrowRight size={14} />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Charts Section */}
      {filteredBudgets.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
          {/* Pie Chart - Spending Distribution */}
          <div className="bg-white dark:bg-gray-800 rounded-2xl p-6 shadow-lg">
            <div className="flex items-center justify-between mb-6">
              <h3 className="text-xl font-bold text-gray-900 dark:text-white flex items-center gap-2">
                <PieChart className="text-[#17B5BD]" size={24} />
                Spending Distribution
              </h3>
            </div>
            {pieChartData.length > 0 ? (
              <ResponsiveContainer width="100%" height={300}>
                <RechartsPie>
                  <Pie
                    data={pieChartData}
                    cx="50%"
                    cy="50%"
                    labelLine={false}
                    label={false}
                    outerRadius={100}
                    innerRadius={40}
                    fill="#17B5BD"
                    dataKey="value"
                    stroke="#ffffff"
                    strokeWidth={2}
                  >
                    {pieChartData.map((entry, index) => (
                      <Cell 
                        key={`cell-${index}`} 
                        fill={PIE_COLORS[index % PIE_COLORS.length]}
                        style={{ filter: 'opacity(0.9)' }}
                      />
                    ))}
                  </Pie>
                  <Tooltip 
                    formatter={(value) => `$${parseFloat(value).toFixed(2)}`}
                    contentStyle={{
                      backgroundColor: 'rgba(255, 255, 255, 0.95)',
                      border: '1px solid #e5e7eb',
                      borderRadius: '8px',
                      padding: '8px 12px',
                      boxShadow: '0 4px 6px rgba(0, 0, 0, 0.1)'
                    }}
                  />
                  <Legend 
                    verticalAlign="bottom" 
                    height={36}
                    formatter={(value) => {
                      const dataPoint = pieChartData.find(d => d.name === value);
                      const amount = dataPoint ? `$${dataPoint.value.toFixed(2)}` : '';
                      return (
                        <span className="text-sm text-gray-700 dark:text-gray-300">
                          {value} {amount && <span className="text-gray-500">({amount})</span>}
                        </span>
                      );
                    }}
                    iconType="circle"
                    wrapperStyle={{ fontSize: '12px', paddingTop: '8px' }}
                  />
                </RechartsPie>
              </ResponsiveContainer>
            ) : (
              <div className="h-[300px] flex flex-col items-center justify-center text-gray-400 dark:text-gray-500">
                <PieChart size={48} className="mb-3 opacity-50" />
                <p className="text-center">No spending data yet</p>
                <p className="text-sm text-center mt-1">Upload receipts to see your spending breakdown</p>
              </div>
            )}
          </div>

          {/* Bar Chart - Budget vs Actual */}
          <div className="bg-white dark:bg-gray-800 rounded-2xl p-6 shadow-lg">
            <div className="flex items-center justify-between mb-6">
              <h3 className="text-xl font-bold text-gray-900 dark:text-white flex items-center gap-2">
                <BarChart3 className="text-[#17B5BD]" size={24} />
                Budget vs Actual
              </h3>
            </div>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={barChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#374151" opacity={0.1} />
                <XAxis 
                  dataKey="category" 
                  tick={{ fill: '#9CA3AF', fontSize: 12 }}
                  angle={-45}
                  textAnchor="end"
                  height={80}
                />
                <YAxis tick={{ fill: '#9CA3AF', fontSize: 12 }} />
                <Tooltip 
                  formatter={(value) => `$${value.toFixed(2)}`}
                  contentStyle={{ 
                    backgroundColor: '#1F2937', 
                    border: 'none', 
                    borderRadius: '8px',
                    color: '#fff'
                  }}
                />
                <Legend />
                <Bar dataKey="Budget" fill="#17B5BD" radius={[8, 8, 0, 0]} />
                <Bar dataKey="Spent" fill="#8b5cf6" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Category Budgets */}
      <div className="mb-8">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-2xl font-bold text-gray-900 dark:text-white">
            Category Budgets
          </h2>
          <div className="flex gap-2">
            <button
              onClick={() => setViewMode('grid')}
              className={`p-2 rounded-lg transition ${
                viewMode === 'grid'
                  ? 'bg-[#17B5BD] text-white'
                  : 'bg-white dark:bg-gray-800 text-gray-600 dark:text-gray-400'
              }`}
            >
              <PieChart size={20} />
            </button>
            <button
              onClick={() => setViewMode('list')}
              className={`p-2 rounded-lg transition ${
                viewMode === 'list'
                  ? 'bg-[#17B5BD] text-white'
                  : 'bg-white dark:bg-gray-800 text-gray-600 dark:text-gray-400'
              }`}
            >
              <BarChart3 size={20} />
            </button>
          </div>
        </div>

        {filteredBudgets.length === 0 ? (
          <div className="bg-white dark:bg-gray-800 rounded-2xl p-12 text-center shadow-lg">
            <div className="w-20 h-20 bg-gray-100 dark:bg-gray-700 rounded-full flex items-center justify-center mx-auto mb-4">
              <Target className="text-gray-400 dark:text-gray-500" size={40} />
            </div>
            <h3 className="text-xl font-bold text-gray-900 dark:text-white mb-2">
              No budgets yet
            </h3>
            <p className="text-gray-600 dark:text-gray-400 mb-6">
              Create your first budget to start tracking your spending
            </p>
            <button
              onClick={() => setShowAddModal(true)}
              className="px-6 py-3 bg-gradient-to-r from-[#17B5BD] to-[#0d9488] text-white font-semibold rounded-xl hover:shadow-xl hover:scale-105 transition inline-flex items-center gap-2"
            >
              <Plus size={20} />
              Create Budget
            </button>
          </div>
        ) : (
          <div className={viewMode === 'grid' ? 'grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6' : 'space-y-4'}>
            {filteredBudgets.map(budget => {
              // Use budget.spent from backend if available, otherwise calculate
              const calculatedSpent = calculateCategorySpending(budget.category);
              const spent = budget.spent !== undefined ? parseFloat(budget.spent) : calculatedSpent;
              const remaining = parseFloat(budget.amount) - spent;
              const progress = getProgress(parseFloat(budget.amount), spent);
              const isOverBudget = spent > parseFloat(budget.amount);
              const isWarning = progress >= 80 && progress < 100;

              if (viewMode === 'grid') {
                return (
                  <div
                    key={budget.id}
                    className={`bg-white dark:bg-gray-800 rounded-2xl p-6 shadow-lg hover:shadow-xl transition border-l-4 ${
                      isOverBudget ? 'border-red-500' :
                      isWarning ? 'border-yellow-500' :
                      'border-[#17B5BD]'
                    }`}
                  >
                    {/* Category Header */}
                    <div className="flex items-center justify-between mb-4">
                      <div className="flex items-center gap-3">
                        {(() => {
                          const IconComponent = getCategoryIcon(budget.category);
                          const colors = getCategoryColor(filteredBudgets.indexOf(budget));
                          return (
                            <div className={`w-12 h-12 bg-gradient-to-br ${colors.bg} rounded-xl flex items-center justify-center shadow-lg`}>
                              <IconComponent className="text-white" size={24} />
                            </div>
                          );
                        })()}
                        <div>
                          <h3 className="font-semibold text-gray-900 dark:text-white">
                            {budget.category}
                          </h3>
                          <p className="text-xs text-gray-500 dark:text-gray-400 capitalize">
                            {budget.period}
                          </p>
                        </div>
                      </div>
                      <div className="flex gap-2">
                        <button
                          onClick={() => deleteBudget(budget.id)}
                          className="p-2 hover:bg-red-50 dark:hover:bg-red-900/20 rounded-lg transition text-gray-400 hover:text-red-600 dark:hover:text-red-400"
                        >
                          <Trash2 size={16} />
                        </button>
                      </div>
                    </div>

                    {/* Amount Display */}
                    <div className="mb-4">
                      <div className="flex items-baseline justify-between mb-2">
                        <span className="text-2xl font-bold text-gray-900 dark:text-white">
                          ${spent.toFixed(2)}
                        </span>
                        <span className="text-sm text-gray-500 dark:text-gray-400">
                          of ${parseFloat(budget.amount).toFixed(2)}
                        </span>
                      </div>

                      {/* Progress Bar */}
                      <div className="relative">
                        <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-3 overflow-hidden">
                          <div 
                            className={`h-3 rounded-full transition-all duration-500 ${getProgressColor(progress)}`}
                            style={{ width: `${Math.min(progress, 100)}%` }}
                          />
                        </div>
                        {isOverBudget && (
                          <div className="absolute -top-1 right-0 flex items-center gap-1 text-red-600 dark:text-red-400">
                            <AlertTriangle size={16} />
                          </div>
                        )}
                      </div>

                      <div className="flex items-center justify-between mt-2">
                        <span className={`text-sm font-semibold ${
                          isOverBudget ? 'text-red-600 dark:text-red-400' :
                          isWarning ? 'text-yellow-600 dark:text-yellow-400' :
                          'text-green-600 dark:text-green-400'
                        }`}>
                          {progress.toFixed(0)}% used
                        </span>
                        <span className={`text-sm font-semibold ${
                          remaining >= 0 ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'
                        }`}>
                          ${Math.abs(remaining).toFixed(2)} {remaining >= 0 ? 'left' : 'over'}
                        </span>
                      </div>
                    </div>

                    {/* Status Badge */}
                    {isOverBudget ? (
                      <div className="flex items-center gap-2 bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-400 px-3 py-2 rounded-lg text-sm font-medium">
                        <AlertTriangle size={16} />
                        Over Budget
                      </div>
                    ) : isWarning ? (
                      <div className="flex items-center gap-2 bg-yellow-50 dark:bg-yellow-900/20 text-yellow-600 dark:text-yellow-400 px-3 py-2 rounded-lg text-sm font-medium">
                        <AlertTriangle size={16} />
                        Approaching Limit
                      </div>
                    ) : (
                      <div className="flex items-center gap-2 bg-green-50 dark:bg-green-900/20 text-green-600 dark:text-green-400 px-3 py-2 rounded-lg text-sm font-medium">
                        <CheckCircle size={16} />
                        On Track
                      </div>
                    )}
                  </div>
                );
              } else {
                // List View
                return (
                  <div
                    key={budget.id}
                    className="bg-white dark:bg-gray-800 rounded-xl p-5 shadow-lg hover:shadow-xl transition"
                  >
                    <div className="flex items-center gap-4">
                      {/* Icon */}
                      {(() => {
                        const IconComponent = getCategoryIcon(budget.category);
                        const colors = getCategoryColor(filteredBudgets.indexOf(budget));
                        return (
                          <div className={`w-14 h-14 bg-gradient-to-br ${colors.bg} rounded-xl flex items-center justify-center shadow-lg flex-shrink-0`}>
                            <IconComponent className="text-white" size={28} />
                          </div>
                        );
                      })()}

                      {/* Content */}
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center justify-between mb-2">
                          <h3 className="font-semibold text-gray-900 dark:text-white">
                            {budget.category}
                          </h3>
                          <div className="flex items-center gap-3">
                            <span className="text-sm text-gray-500 dark:text-gray-400">
                              ${spent.toFixed(2)} / ${parseFloat(budget.amount).toFixed(2)}
                            </span>
                            <button
                              onClick={() => deleteBudget(budget.id)}
                              className="p-2 hover:bg-red-50 dark:hover:bg-red-900/20 rounded-lg transition text-gray-400 hover:text-red-600 dark:hover:text-red-400"
                            >
                              <Trash2 size={16} />
                            </button>
                          </div>
                        </div>

                        {/* Progress Bar */}
                        <div className="flex items-center gap-3">
                          <div className="flex-1">
                            <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-2">
                              <div 
                                className={`h-2 rounded-full transition-all ${getProgressColor(progress)}`}
                                style={{ width: `${Math.min(progress, 100)}%` }}
                              />
                            </div>
                          </div>
                          <span className={`text-sm font-semibold ${
                            isOverBudget ? 'text-red-600 dark:text-red-400' :
                            isWarning ? 'text-yellow-600 dark:text-yellow-400' :
                            'text-green-600 dark:text-green-400'
                          }`}>
                            {progress.toFixed(0)}%
                          </span>
                        </div>
                      </div>
                    </div>
                  </div>
                );
              }
            })}
          </div>
        )}
      </div>

      {/* How It Works Section */}
      <div className="bg-white dark:bg-gray-800 rounded-2xl p-6 shadow-lg mb-6 border border-gray-200 dark:border-gray-700">
        <div className="flex items-start gap-4 mb-4">
          <div className="p-3 bg-gradient-to-br from-[#17B5BD]/10 to-[#0d9488]/10 rounded-xl">
            <Lightbulb className="text-[#17B5BD]" size={24} />
          </div>
          <div className="flex-1">
            <h3 className="text-xl font-bold text-gray-900 dark:text-white mb-2">How Budget Tracking Works</h3>
            <p className="text-gray-600 dark:text-gray-400 mb-4">
              When you create a budget for a category (e.g., "$100 weekly for Software & Subscriptions"), 
              your spending is automatically tracked when you add receipts or expenses with the same category.
            </p>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="flex items-start gap-3">
                <div className="w-8 h-8 bg-blue-100 dark:bg-blue-900/30 rounded-lg flex items-center justify-center flex-shrink-0">
                  <span className="text-blue-600 dark:text-blue-400 font-bold">1</span>
                </div>
                <div>
                  <p className="font-semibold text-gray-900 dark:text-white text-sm">Create Budget</p>
                  <p className="text-xs text-gray-600 dark:text-gray-400">Set a budget for a category (e.g., $100/week for Software)</p>
                </div>
              </div>
              <div className="flex items-start gap-3">
                <div className="w-8 h-8 bg-green-100 dark:bg-green-900/30 rounded-lg flex items-center justify-center flex-shrink-0">
                  <span className="text-green-600 dark:text-green-400 font-bold">2</span>
                </div>
                <div>
                  <p className="font-semibold text-gray-900 dark:text-white text-sm">Add Expenses</p>
                  <p className="text-xs text-gray-600 dark:text-gray-400">Upload receipts or add expenses with matching categories</p>
                </div>
              </div>
              <div className="flex items-start gap-3">
                <div className="w-8 h-8 bg-purple-100 dark:bg-purple-900/30 rounded-lg flex items-center justify-center flex-shrink-0">
                  <span className="text-purple-600 dark:text-purple-400 font-bold">3</span>
                </div>
                <div>
                  <p className="font-semibold text-gray-900 dark:text-white text-sm">See Progress</p>
                  <p className="text-xs text-gray-600 dark:text-gray-400">Your budget automatically updates to show spending vs. limit</p>
                </div>
              </div>
            </div>
            <div className="mt-4 p-4 bg-blue-50 dark:bg-blue-900/20 rounded-lg border border-blue-200 dark:border-blue-800">
              <p className="text-sm text-blue-900 dark:text-blue-200">
                <strong>Example:</strong> If you set a $100 weekly budget for "Software & Subscriptions" and add 
                an expense of $50 with the same category, you'll see $50/$100 (50% used) in your budget card.
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Budget Tips Section */}
      <div className="bg-gradient-to-br from-blue-500 to-purple-600 rounded-2xl p-8 shadow-xl text-white">
        <div className="flex items-start gap-4">
          <div className="p-3 bg-white/20 rounded-xl">
            <Lightbulb size={32} />
          </div>
          <div className="flex-1">
            <h3 className="text-2xl font-bold mb-3">Budget Mastery Tips</h3>
            <ul className="space-y-2 text-blue-50">
              <li className="flex items-start gap-2">
                <CheckCircle size={20} className="flex-shrink-0 mt-0.5" />
                <span>Set realistic budgets based on your past spending patterns</span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle size={20} className="flex-shrink-0 mt-0.5" />
                <span>Review and adjust your budgets monthly for better accuracy</span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle size={20} className="flex-shrink-0 mt-0.5" />
                <span>You'll receive notifications when you reach 80% of any budget</span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle size={20} className="flex-shrink-0 mt-0.5" />
                <span>Make sure expense categories match your budget categories exactly</span>
              </li>
            </ul>
          </div>
        </div>
      </div>

      {/* Add Budget Modal */}
      {showAddModal && (
        <AddBudgetModal
          onClose={() => setShowAddModal(false)}
          onSuccess={() => {
            setShowAddModal(false);
            loadData(); // Refresh both budgets and expenses
          }}
        />
      )}
    </div>
  );
}