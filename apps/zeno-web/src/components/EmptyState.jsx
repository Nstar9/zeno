import { motion } from 'framer-motion';

function EmptyState({ onUploadClick }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="text-center py-16 px-4"
    >
      <motion.div
        animate={{ 
          y: [0, -10, 0],
        }}
        transition={{
          duration: 2,
          repeat: Infinity,
          ease: "easeInOut"
        }}
        className="text-8xl mb-6"
      >
        📸
      </motion.div>
      <h3 className="text-2xl font-bold text-gray-900 mb-2">
        No receipts yet
      </h3>
      <p className="text-gray-600 mb-8 max-w-md mx-auto">
        Upload your first receipt and let AI extract the details automatically. 
        It takes less than 5 seconds!
      </p>
      <button
        onClick={onUploadClick}
        className="px-8 py-3 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 transition-colors shadow-lg shadow-blue-600/30"
      >
        Upload Your First Receipt
      </button>
    </motion.div>
  );
}

export default EmptyState;