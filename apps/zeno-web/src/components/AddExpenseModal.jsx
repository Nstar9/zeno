import { useState } from 'react';
import { X, Loader } from 'lucide-react';
import api from '../services/api';
import { usePreferences } from '../contexts/PreferencesContext';
import { getCurrencySymbol } from '../utils/formatters';

export default function AddExpenseModal({ onClose, onSuccess }) {
  const { preferences } = usePreferences();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [formData, setFormData] = useState({
    vendor_name: '',
    amount: '',
    transaction_date: new Date().toISOString().split('T')[0],
    category: '',
    notes: ''
  });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const response = await api.post('/receipts/', {
        vendor: formData.vendor_name, // Map vendor_name to vendor
        vendor_name: formData.vendor_name, // Also include vendor_name for compatibility
        amount: parseFloat(formData.amount),
        date: formData.transaction_date, // Map transaction_date to date
        transaction_date: formData.transaction_date,
        category: formData.category,
        notes: formData.notes || ''
      });
      onSuccess();
      onClose();
    } catch (err) {
      console.error('Save error:', err);
      setError(err.response?.data?.message || 'Failed to add expense');
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/50 backdrop-blur-sm z-50 flex items-center justify-center p-4">
      <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-2xl max-w-lg w-full">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200 dark:border-gray-800">
          <div>
            <h2 className="text-2xl font-bold text-gray-900 dark:text-white">
              Add Expense Manually
            </h2>
            <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
              Enter expense details manually
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 transition"
          >
            <X size={24} />
          </button>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {error && (
            <div className="p-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-xl">
              <p className="text-red-800 dark:text-red-400 text-sm">{error}</p>
            </div>
          )}

          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Vendor Name *
            </label>
            <input
              type="text"
              required
              value={formData.vendor_name}
              onChange={(e) => setFormData({...formData, vendor_name: e.target.value})}
              className="w-full px-4 py-2.5 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#17B5BD] text-gray-900 dark:text-white"
              placeholder="e.g., Starbucks"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Amount *
            </label>
            <div className="relative">
              <span className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-400 font-semibold text-lg">
                {getCurrencySymbol(preferences.currency)}
              </span>
              <input
                type="number"
                step="0.01"
                required
                value={formData.amount}
                onChange={(e) => setFormData({...formData, amount: e.target.value})}
                className="w-full pl-12 pr-4 py-2.5 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#17B5BD] text-gray-900 dark:text-white"
                placeholder="0.00"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Date *
            </label>
            <input
              type="date"
              required
              value={formData.transaction_date}
              onChange={(e) => setFormData({...formData, transaction_date: e.target.value})}
              className="w-full px-4 py-2.5 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#17B5BD] text-gray-900 dark:text-white"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Category *
            </label>
            <select
              required
              value={formData.category}
              onChange={(e) => setFormData({...formData, category: e.target.value})}
              className="w-full px-4 py-2.5 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#17B5BD] text-gray-900 dark:text-white"
            >
              <option value="">Select category</option>
              <option value="Travel">Travel ✈️</option>
              <option value="Software">Software 💻</option>
              <option value="Meals & Entertainment">Meals & Entertainment 🍽️</option>
              <option value="Office Supplies">Office Supplies 📎</option>
              <option value="Marketing">Marketing 📢</option>
              <option value="Utilities">Utilities ⚡</option>
              <option value="Professional Services">Professional Services 👔</option>
              <option value="Other">Other 📋</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Notes (optional)
            </label>
            <textarea
              value={formData.notes}
              onChange={(e) => setFormData({...formData, notes: e.target.value})}
              rows={3}
              className="w-full px-4 py-2.5 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#17B5BD] text-gray-900 dark:text-white resize-none"
              placeholder="Add any additional notes..."
            />
          </div>

          {/* Footer */}
          <div className="flex items-center justify-end gap-3 pt-4">
            <button
              type="button"
              onClick={onClose}
              className="px-6 py-2.5 text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-xl transition-all font-medium"
              disabled={loading}
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="px-6 py-2.5 bg-gradient-to-r from-[#17B5BD] to-[#0d9488] text-white rounded-xl hover:shadow-xl hover:shadow-[#17B5BD]/30 transition-all font-medium disabled:opacity-50 flex items-center gap-2"
            >
              {loading && <Loader className="animate-spin" size={16} />}
              {loading ? 'Adding...' : 'Add Expense'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}