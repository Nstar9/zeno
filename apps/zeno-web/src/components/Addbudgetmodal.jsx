import { useState, useEffect } from 'react';
import { 
  X, 
  Plane, 
  Monitor, 
  Coffee, 
  Paperclip, 
  Megaphone, 
  Zap, 
  Briefcase, 
  FileText,
  AlertCircle,
  CheckCircle
} from 'lucide-react';
import api from '../services/api';
import { usePreferences } from '../contexts/PreferencesContext';
import { getCurrencySymbol } from '../utils/formatters';

export default function AddBudgetModal({ onClose, onSuccess }) {
  const { preferences } = usePreferences();
  const [formData, setFormData] = useState({
    category: '',
    amount: '',
    period: 'monthly'
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const categories = [
    { name: 'Travel', icon: Plane },
    { name: 'Software & Subscriptions', icon: Monitor },
    { name: 'Meals & Entertainment', icon: Coffee },
    { name: 'Office Supplies', icon: Paperclip },
    { name: 'Marketing', icon: Megaphone },
    { name: 'Utilities', icon: Zap },
    { name: 'Professional Services', icon: Briefcase },
    { name: 'Other', icon: FileText }
  ];

  // Handle ESC key to close modal
  useEffect(() => {
    const handleEscKey = (e) => {
      if (e.key === 'Escape') {
        console.log('ESC pressed - closing modal');
        onClose();
      }
    };

    // Add event listener
    document.addEventListener('keydown', handleEscKey);

    // Cleanup
    return () => {
      document.removeEventListener('keydown', handleEscKey);
    };
  }, [onClose]);

  // Prevent body scroll when modal is open
  useEffect(() => {
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = 'unset';
    };
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    console.log('Form submitted with data:', formData);

    // Validation
    if (!formData.category) {
      setError('Please select a category');
      return;
    }

    if (!formData.amount || parseFloat(formData.amount) <= 0) {
      setError('Please enter a valid amount');
      return;
    }

    setLoading(true);

    try {
      console.log('Sending request to backend...');
      
      const response = await api.post('/budgets/', {
        category: formData.category,
        amount: parseFloat(formData.amount),
        period: formData.period
      });

      console.log('Success response:', response.data);
      
      if (onSuccess) {
        onSuccess();
      }
      onClose();
      
    } catch (err) {
      console.error('Error creating budget:', err);
      console.error('Error response:', err.response?.data);
      
      // Show detailed error
      if (err.response?.status === 404) {
        setError('Backend endpoint not found. Please create the /budgets/ endpoint.');
      } else if (err.response?.status === 401) {
        setError('Not authenticated. Please log in again.');
      } else if (err.response?.status === 400) {
        const errorMsg = err.response?.data?.error || err.response?.data?.message || 'Failed to create budget';
        setError(errorMsg);
        // If budget already exists, provide more helpful message
        if (errorMsg.toLowerCase().includes('already exists')) {
          setError(`${errorMsg}. Please delete the existing budget first or choose a different period.`);
        }
      } else {
        setError(err.response?.data?.error || err.response?.data?.message || err.message || 'Failed to create budget');
      }
    } finally {
      setLoading(false);
    }
  };

  // Close modal when clicking outside (backdrop)
  const handleBackdropClick = (e) => {
    // Only close if clicking the backdrop itself, not its children
    if (e.target === e.currentTarget) {
      console.log('Backdrop clicked - closing modal');
      onClose();
    }
  };

  return (
    <div 
      className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50 p-4 animate-fadeIn"
      onClick={handleBackdropClick}
    >
      <div 
        className="bg-white dark:bg-gray-900 rounded-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto shadow-2xl animate-slideUp"
        onClick={(e) => e.stopPropagation()} // Prevent backdrop click when clicking inside modal
      >
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200 dark:border-gray-800 sticky top-0 bg-white dark:bg-gray-900 z-10">
          <h2 className="text-2xl font-bold text-gray-900 dark:text-white">
            Create Budget
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="p-2 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg transition-colors"
            aria-label="Close modal"
          >
            <X size={20} className="text-gray-500 dark:text-gray-400" />
          </button>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} className="p-6 space-y-6">
          {error && (
            <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-xl p-4 flex items-start gap-3 animate-shake">
              <AlertCircle size={20} className="text-red-600 dark:text-red-400 flex-shrink-0 mt-0.5" />
              <div>
                <p className="text-red-600 dark:text-red-400 text-sm font-medium">Error</p>
                <p className="text-red-600 dark:text-red-400 text-sm mt-1">{error}</p>
              </div>
            </div>
          )}

          {/* Category Selection */}
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">
              Select Category
            </label>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              {categories.map(({ name, icon: Icon }) => {
                const isSelected = formData.category === name;
                
                return (
                  <button
                    key={name}
                    type="button"
                    onClick={() => {
                      console.log('Category selected:', name);
                      setFormData({ ...formData, category: name });
                    }}
                    className={`
                      p-4 rounded-xl border-2 transition-all
                      ${isSelected 
                        ? 'border-[#17B5BD] bg-[#17B5BD]/10 dark:bg-[#17B5BD]/20 scale-105' 
                        : 'border-gray-200 dark:border-gray-700 hover:border-gray-300 dark:hover:border-gray-600 hover:bg-gray-50 dark:hover:bg-gray-800/50'
                      }
                    `}
                  >
                    <Icon
                      size={24}
                      className={`mx-auto mb-2 ${
                        isSelected
                          ? 'text-[#17B5BD]'
                          : 'text-gray-400 dark:text-gray-500'
                      }`}
                    />
                    <p className={`
                      text-xs font-medium text-center
                      ${isSelected 
                        ? 'text-[#17B5BD] dark:text-[#17B5BD]' 
                        : 'text-gray-700 dark:text-gray-300'
                      }
                    `}>
                      {name}
                    </p>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Budget Amount */}
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Budget Amount
            </label>
            <div className="relative">
              <div className="absolute inset-y-0 left-0 flex items-center pl-4 pointer-events-none">
                <span className="text-gray-400 dark:text-gray-500 font-semibold text-lg">
                  {getCurrencySymbol(preferences.currency)}
                </span>
              </div>
              <input
                type="number"
                step="0.01"
                min="0"
                value={formData.amount}
                onChange={(e) => setFormData({ ...formData, amount: e.target.value })}
                placeholder="0.00"
                className="
                  w-full pl-11 pr-4 py-3 
                  bg-white dark:bg-gray-800 
                  border border-gray-300 dark:border-gray-700 
                  rounded-xl 
                  text-gray-900 dark:text-gray-100
                  placeholder-gray-400 dark:placeholder-gray-500
                  focus:ring-2 focus:ring-[#17B5BD] focus:border-transparent
                  transition
                "
                required
              />
            </div>
          </div>

          {/* Budget Period */}
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Budget Period
            </label>
            <select
              value={formData.period}
              onChange={(e) => setFormData({ ...formData, period: e.target.value })}
              className="
                w-full px-4 py-3 
                bg-white dark:bg-gray-800 
                border border-gray-300 dark:border-gray-700 
                rounded-xl 
                text-gray-900 dark:text-gray-100
                focus:ring-2 focus:ring-[#17B5BD] focus:border-transparent
                transition
              "
            >
              <option value="weekly">Weekly</option>
              <option value="monthly">Monthly</option>
              <option value="quarterly">Quarterly</option>
              <option value="yearly">Yearly</option>
            </select>
          </div>

          {/* Budget Tip */}
          <div className="bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded-xl p-4 flex items-start gap-3">
            <div className="flex-shrink-0 mt-0.5">
              💡
            </div>
            <p className="text-sm text-blue-700 dark:text-blue-300">
              <strong>Tip:</strong> Set realistic budgets based on your past spending patterns. 
              You'll receive notifications when you reach 80% of your budget.
            </p>
          </div>

          {/* Action Buttons */}
          <div className="flex gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              disabled={loading}
              className="
                flex-1 px-6 py-3 
                border-2 border-gray-300 dark:border-gray-700 
                text-gray-700 dark:text-gray-300 
                font-medium rounded-xl 
                hover:bg-gray-50 dark:hover:bg-gray-800 
                transition 
                disabled:opacity-50 disabled:cursor-not-allowed
              "
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="
                flex-1 px-6 py-3 
                bg-gradient-to-r from-[#17B5BD] to-[#0d9488] 
                text-white font-medium rounded-xl 
                hover:shadow-lg hover:scale-[1.02] 
                active:scale-[0.98]
                transition 
                disabled:opacity-50 disabled:cursor-not-allowed
                flex items-center justify-center gap-2
              "
            >
              {loading ? (
                <>
                  <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                  Creating...
                </>
              ) : (
                <>
                  <CheckCircle size={20} />
                  Create Budget
                </>
              )}
            </button>
          </div>
        </form>
      </div>

      {/* Add custom animations in your CSS */}
      <style jsx>{`
        @keyframes fadeIn {
          from { opacity: 0; }
          to { opacity: 1; }
        }
        @keyframes slideUp {
          from {
            opacity: 0;
            transform: translateY(20px);
          }
          to {
            opacity: 1;
            transform: translateY(0);
          }
        }
        @keyframes shake {
          0%, 100% { transform: translateX(0); }
          25% { transform: translateX(-10px); }
          75% { transform: translateX(10px); }
        }
        .animate-fadeIn {
          animation: fadeIn 0.2s ease-out;
        }
        .animate-slideUp {
          animation: slideUp 0.3s ease-out;
        }
        .animate-shake {
          animation: shake 0.3s ease-in-out;
        }
      `}</style>
    </div>
  );
}