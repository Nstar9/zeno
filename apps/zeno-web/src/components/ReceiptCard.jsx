import { motion } from 'framer-motion';
import { useState } from 'react';

function ReceiptCard({ receipt, onEdit, onDelete }) {
  const [imageLoaded, setImageLoaded] = useState(false);

  const categoryEmojis = {
    'Office Supplies': '📎',
    'Travel': '✈️',
    'Meals & Entertainment': '🍽️',
    'Software & Subscriptions': '💻',
    'Marketing': '📢',
    'Utilities': '⚡',
    'Professional Services': '👔',
    'Other': '📋',
  };

  const formatDate = (dateString) => {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  };

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.95 }}
      whileHover={{ y: -4 }}
      transition={{ duration: 0.2 }}
      className="bg-white rounded-xl overflow-hidden shadow-sm border border-gray-100 hover:border-gray-200 hover:shadow-md group"
    >
      {/* Receipt Image */}
      <div className="relative h-48 bg-gray-100 overflow-hidden">
        {!imageLoaded && (
          <div className="absolute inset-0 flex items-center justify-center">
            <div className="w-8 h-8 border-2 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
          </div>
        )}
        <img
          src={receipt.image_url}
          alt={receipt.vendor_name}
          onLoad={() => setImageLoaded(true)}
          className={`w-full h-full object-cover transition-all duration-300 group-hover:scale-105 ${
            imageLoaded ? 'opacity-100' : 'opacity-0'
          }`}
        />
        
        {/* Category Badge */}
        <div className="absolute top-3 right-3 px-3 py-1 bg-white/90 backdrop-blur-sm rounded-full text-sm font-medium text-gray-700 shadow-sm">
          <span className="mr-1">{categoryEmojis[receipt.category] || '📋'}</span>
          {receipt.category}
        </div>
      </div>

      {/* Receipt Details */}
      <div className="p-4">
        {/* Vendor & Amount */}
        <div className="flex items-start justify-between mb-3">
          <div className="flex-1 min-w-0">
            <h3 className="text-lg font-semibold text-gray-900 truncate">
              {receipt.vendor_name || 'Unknown Vendor'}
            </h3>
            <p className="text-sm text-gray-500 mt-1">
              {formatDate(receipt.transaction_date || receipt.created_at)}
            </p>
          </div>
          <div className="ml-4 text-right">
            <p className="text-2xl font-bold text-gray-900">
              ${parseFloat(receipt.amount).toFixed(2)}
            </p>
            <p className="text-xs text-gray-500">{receipt.currency || 'USD'}</p>
          </div>
        </div>

        {/* Notes (if any) */}
        {receipt.notes && (
          <p className="text-sm text-gray-600 mb-3 line-clamp-2">
            {receipt.notes}
          </p>
        )}

        {/* Action Buttons */}
        <div className="flex items-center space-x-2 pt-3 border-t border-gray-100">
          <button
            onClick={() => onEdit(receipt)}
            className="flex-1 px-4 py-2 text-sm font-medium text-gray-700 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors"
          >
            Edit
          </button>
          <button
            onClick={() => onDelete(receipt.id)}
            className="flex-1 px-4 py-2 text-sm font-medium text-red-600 bg-red-50 rounded-lg hover:bg-red-100 transition-colors"
          >
            Delete
          </button>
        </div>
      </div>
    </motion.div>
  );
}

export default ReceiptCard;