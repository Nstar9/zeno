import { useState, useCallback } from 'react';
import { X, Upload, Loader, CheckCircle, AlertCircle, AlertTriangle } from 'lucide-react';
import { useDropzone } from 'react-dropzone';
import api, { duplicateAPI } from '../services/api';
import { usePreferences } from '../contexts/PreferencesContext';
import { getCurrencySymbol } from '../utils/formatters';
import { EXPENSE_CATEGORIES } from '../constants/categories';

// How long we wait for the worker before offering to move on. Extraction is
// usually a few seconds; this is the ceiling before we stop asking the
// customer to stare at a spinner.
const READ_TIMEOUT_MS = 45000;
const POLL_INTERVAL_MS = 1200;

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * Wait for the background worker to finish reading a receipt.
 *
 * Resolves with the receipt whatever happens -- complete, failed, or still
 * pending when we stop waiting. The caller decides what to show; this never
 * throws, because a polling error must not lose an upload that succeeded.
 */
async function waitForExtraction(receiptId, { signal } = {}) {
  const deadline = Date.now() + READ_TIMEOUT_MS;
  let latest = null;

  while (Date.now() < deadline) {
    if (signal?.aborted) return latest;
    try {
      const { data } = await api.get(`/receipts/${receiptId}`);
      latest = data.receipt || data;
      const status = latest?.processing_status;
      if (status === 'complete' || status === 'failed' || status === 'manual') {
        return latest;
      }
    } catch {
      // Transient. Keep waiting -- the receipt is stored either way.
    }
    await sleep(POLL_INTERVAL_MS);
  }

  return latest;
}

function buildFormFromReceipt(receipt, extracted) {
  return {
    vendor_name: receipt?.vendor_name || extracted?.vendor || '',
    amount: receipt?.amount != null ? String(receipt.amount) : extracted?.amount != null ? String(extracted.amount) : '',
    transaction_date: receipt?.transaction_date || extracted?.date || new Date().toISOString().split('T')[0],
    category: receipt?.category || extracted?.category || 'Other',
    notes: receipt?.notes || '',
  };
}

export default function ReceiptUploader({ onClose, onSuccess, onOptimisticAdd }) {
  const { preferences } = usePreferences();
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const [step, setStep] = useState(1);
  const [optimisticId, setOptimisticId] = useState(null);
  const [receiptId, setReceiptId] = useState(null);
  const [imageUrl, setImageUrl] = useState(null);
  const [extractionFailed, setExtractionFailed] = useState(false);
  const [reading, setReading] = useState(false);
  const [extractionConfidence, setExtractionConfidence] = useState(null);
  const [duplicateWarning, setDuplicateWarning] = useState(null);
  const [duplicateDismissed, setDuplicateDismissed] = useState(false);
  const [formData, setFormData] = useState({
    vendor_name: '',
    amount: '',
    transaction_date: new Date().toISOString().split('T')[0],
    category: 'Other',
    notes: '',
  });

  const onDrop = useCallback(async (acceptedFiles) => {
    const file = acceptedFiles[0];
    if (!file) return;

    setUploading(true);
    setError(null);
    setDuplicateWarning(null);
    setDuplicateDismissed(false);

    const tempId = `temp-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
    setOptimisticId(tempId);

    if (onOptimisticAdd) {
      onOptimisticAdd({
        id: tempId,
        vendor_name: file.name.split('.')[0] || 'Receipt',
        amount: 0,
        category: 'Other',
        transaction_date: new Date().toISOString().split('T')[0],
        notes: '',
        isPending: true,
        image_url: URL.createObjectURL(file),
      });
    }

    try {
      const formDataUpload = new FormData();
      formDataUpload.append('file', file);

      // The upload returns as soon as the file is stored. Reading it happens
      // in a background worker, so we show an honest "reading" state instead
      // of holding the request open.
      const response = await api.post('/receipts/upload', formDataUpload);
      const uploaded = response.data.receipt;

      setReceiptId(uploaded?.id);
      setImageUrl(uploaded?.image_url);
      setDuplicateWarning(response.data.duplicate_warning || null);
      setUploading(false);
      setReading(true);
      setStep(2);

      const receipt = (await waitForExtraction(uploaded?.id)) || uploaded;
      const status = receipt?.processing_status;

      setReading(false);
      setExtractionFailed(status === 'failed' || status === 'pending' || status === 'processing');
      setExtractionConfidence(receipt?.extraction_confidence ?? null);
      setFormData(buildFormFromReceipt(receipt, null));
      setImageUrl(receipt?.image_url || uploaded?.image_url);

      if (onOptimisticAdd) {
        onOptimisticAdd(null, tempId);
      }
    } catch (err) {
      console.error('Upload error:', err);
      const code = err.response?.data?.code;
      const msg = err.response?.data?.message || 'Failed to upload receipt';
      setError(code === 'PLAN_REQUIRED' ? `${msg} See /pricing` : msg);
      if (onOptimisticAdd) {
        onOptimisticAdd(null, tempId);
      }
    } finally {
      setUploading(false);
    }
  }, [onOptimisticAdd]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'image/*': ['.png', '.jpg', '.jpeg', '.webp', '.gif'],
      'application/pdf': ['.pdf'],
    },
    maxFiles: 1,
    disabled: uploading,
  });

  const handleSave = async (e) => {
    e.preventDefault();
    if (!receiptId) return;

    setUploading(true);
    setError(null);

    try {
      const response = await api.put(`/receipts/${receiptId}`, {
        vendor_name: formData.vendor_name,
        amount: parseFloat(formData.amount),
        transaction_date: formData.transaction_date,
        category: formData.category,
        notes: formData.notes || '',
        is_verified: true,
      });

      const saved = response.data.receipt;
      if (onOptimisticAdd && saved) {
        onOptimisticAdd({
          ...saved,
          isPending: false,
        });
      }

      onSuccess();
    } catch (err) {
      console.error('Save error:', err);
      setError(err.response?.data?.message || 'Failed to save expense');
      setUploading(false);
    }
  };

  const handleMergeDuplicate = async () => {
    if (!duplicateWarning || !receiptId) return;

    setUploading(true);
    setError(null);

    try {
      await api.put(`/receipts/${duplicateWarning.receipt_id}`, {
        vendor_name: formData.vendor_name,
        amount: parseFloat(formData.amount),
        transaction_date: formData.transaction_date,
        category: formData.category,
        notes: formData.notes || '',
        is_verified: true,
      });

      await duplicateAPI.merge({
        primary_receipt_id: duplicateWarning.receipt_id,
        duplicate_receipt_id: receiptId,
        keep_image_from: 'duplicate',
      });

      onSuccess();
    } catch (err) {
      console.error('Merge error:', err);
      setError(err.response?.data?.message || 'Failed to merge duplicates');
      setUploading(false);
    }
  };

  const handleDismissDuplicate = async () => {
    if (!duplicateWarning || !receiptId) return;

    try {
      await duplicateAPI.dismiss({
        receipt_id: receiptId,
        dismissed_receipt_id: duplicateWarning.receipt_id,
      });
      setDuplicateDismissed(true);
    } catch (err) {
      console.error('Dismiss duplicate error:', err);
    }
  };

  const handleClose = async () => {
    if (step === 2 && receiptId && extractionFailed) {
      const shouldDelete = window.confirm(
        'AI extraction failed. Delete this receipt draft?'
      );
      if (shouldDelete) {
        try {
          await api.delete(`/receipts/${receiptId}`);
        } catch (err) {
          console.error('Failed to delete draft receipt:', err);
        }
      }
    }
    onClose();
  };

  const stepTwoTitle = reading
    ? 'Reading your receipt…'
    : extractionFailed
      ? 'Enter the details yourself'
      : 'Review extracted details';

  return (
    <div className="fixed inset-0 bg-black/50 backdrop-blur-sm z-50 flex items-center justify-center p-4">
      <div className="bg-white dark:bg-gray-900 rounded-2xl shadow-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between p-6 border-b border-gray-200 dark:border-gray-800">
          <div>
            <h2 className="text-2xl font-bold text-gray-900 dark:text-white">Upload Receipt</h2>
            <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">{step === 1 ? 'Upload an image of your receipt' : stepTwoTitle}</p>
          </div>
          <button type="button" onClick={handleClose} className="p-2 text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 transition">
            <X size={24} />
          </button>
        </div>
        <div className="p-6">
          {error && (
            <div className="mb-6 p-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-xl flex items-start gap-3">
              <AlertCircle className="text-red-600 flex-shrink-0 mt-0.5" size={20} />
              <p className="text-red-800 dark:text-red-400 text-sm">{error}</p>
            </div>
          )}
          {step === 2 && reading ? (
            <div className="py-12 flex flex-col items-center gap-5 text-center">
              {imageUrl && (
                <img
                  src={imageUrl}
                  alt=""
                  className="max-h-40 rounded-xl border border-gray-200 dark:border-gray-800 object-contain"
                />
              )}
              <Loader className="animate-spin text-[#17B5BD]" size={36} />
              <div>
                <p className="text-lg font-semibold text-gray-900 dark:text-white">Reading your receipt…</p>
                {/* Say the true thing: it is saved. That is what a worried
                    person needs to hear while they wait. */}
                <p className="text-sm text-gray-600 dark:text-gray-400 mt-1 max-w-sm">
                  It's saved already — this usually takes a few seconds. You can
                  close this and it will finish on its own.
                </p>
              </div>
              <button
                type="button"
                onClick={() => { setReading(false); setExtractionFailed(true); }}
                className="text-sm font-semibold text-[#17B5BD] hover:underline"
              >
                Enter the details myself
              </button>
            </div>
          ) : step === 1 ? (
            <div
              {...getRootProps()}
              className={`border-2 border-dashed rounded-2xl p-12 text-center cursor-pointer transition-all ${isDragActive ? 'border-[#17B5BD] bg-[#17B5BD]/5' : 'border-gray-300 dark:border-gray-700 hover:border-[#17B5BD] hover:bg-gray-50 dark:hover:bg-gray-800/50'} ${uploading ? 'opacity-50 cursor-not-allowed' : ''}`}
            >
              <input {...getInputProps()} />
              {uploading ? (
                <div className="flex flex-col items-center gap-4">
                  <Loader className="animate-spin text-[#17B5BD]" size={48} />
                  <p className="text-gray-600 dark:text-gray-400 font-medium">Saving your receipt…</p>
                </div>
              ) : (
                <div className="flex flex-col items-center gap-4">
                  <div className="w-16 h-16 bg-gradient-to-br from-[#17B5BD] to-[#0d9488] rounded-2xl flex items-center justify-center">
                    <Upload className="text-white" size={32} />
                  </div>
                  <div>
                    <p className="text-lg font-semibold text-gray-900 dark:text-white mb-1">{isDragActive ? 'Drop your receipt here' : 'Drag & drop your receipt'}</p>
                    <p className="text-gray-600 dark:text-gray-400 text-sm">or click to browse • PNG, JPG, WebP or PDF up to 10MB</p>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <form onSubmit={handleSave} className="space-y-6">
              {extractionFailed ? (
                <div className="p-4 bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800 rounded-xl flex items-start gap-3">
                  <AlertTriangle className="text-amber-600 flex-shrink-0 mt-0.5" size={20} />
                  <div>
                    <p className="text-amber-800 dark:text-amber-400 font-semibold text-sm">Zeno couldn&apos;t read this one</p>
                    {/* The receipt itself is stored either way -- say so, or a
                        customer assumes the upload failed and does it again. */}
                    <p className="text-amber-700 dark:text-amber-300 text-xs mt-1">
                      Your receipt image is saved. Fill in the details below and
                      it will be filed exactly the same way.
                    </p>
                  </div>
                </div>
              ) : (
                <div className="p-4 bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-xl flex items-start gap-3">
                  <CheckCircle className="text-green-600 flex-shrink-0 mt-0.5" size={20} />
                  <div>
                    <p className="text-green-800 dark:text-green-400 font-semibold text-sm">Receipt processed — please verify the details</p>
                    <p className="text-green-700 dark:text-green-300 text-xs mt-1">
                      {extractionConfidence != null && `${Math.round(extractionConfidence * 100)}% confidence • `}Confirm or edit before saving.
                    </p>
                  </div>
                </div>
              )}
              {duplicateWarning && !duplicateDismissed && (
                <div className="p-4 bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-800 rounded-xl flex items-start gap-3">
                  <AlertTriangle className="text-yellow-600 flex-shrink-0 mt-0.5" size={20} />
                  <div className="flex-1">
                    <p className="text-yellow-800 dark:text-yellow-400 font-semibold text-sm">Possible duplicate detected</p>
                    <p className="text-yellow-700 dark:text-yellow-300 text-xs mt-1">
                      Matches {duplicateWarning.duplicate_receipt?.vendor_name} (${duplicateWarning.duplicate_receipt?.amount}) — {Math.round((duplicateWarning.confidence || 0) * 100)}% confidence
                      {duplicateWarning.reasons?.length ? `: ${duplicateWarning.reasons.join(', ')}` : ''}
                    </p>
                    <div className="flex gap-2 mt-3">
                      <button type="button" onClick={handleMergeDuplicate} disabled={uploading} className="px-3 py-1.5 text-xs font-medium bg-yellow-600 text-white rounded-lg hover:bg-yellow-700 disabled:opacity-50">Merge with existing</button>
                      <button type="button" onClick={handleDismissDuplicate} disabled={uploading} className="px-3 py-1.5 text-xs font-medium border border-yellow-600 text-yellow-700 dark:text-yellow-400 rounded-lg hover:bg-yellow-100 dark:hover:bg-yellow-900/30">Keep both</button>
                    </div>
                  </div>
                </div>
              )}
              {imageUrl && (
                <div className="flex justify-center">
                  <img src={imageUrl} alt="Receipt preview" className="max-h-40 rounded-lg border border-gray-200 dark:border-gray-700 object-contain" />
                </div>
              )}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="sm:col-span-2">
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Vendor Name *</label>
                  <input type="text" required value={formData.vendor_name} onChange={(e) => setFormData({ ...formData, vendor_name: e.target.value })} className="w-full px-4 py-2.5 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#17B5BD] text-gray-900 dark:text-white" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Amount *</label>
                  <div className="relative">
                    <span className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-400 font-semibold">{getCurrencySymbol(preferences.currency)}</span>
                    <input type="number" step="0.01" required value={formData.amount} onChange={(e) => setFormData({ ...formData, amount: e.target.value })} className="w-full pl-10 pr-4 py-2.5 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#17B5BD] text-gray-900 dark:text-white" />
                  </div>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Date *</label>
                  <input type="date" required value={formData.transaction_date} onChange={(e) => setFormData({ ...formData, transaction_date: e.target.value })} className="w-full px-4 py-2.5 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#17B5BD] text-gray-900 dark:text-white" />
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Category *</label>
                  <select required value={formData.category} onChange={(e) => setFormData({ ...formData, category: e.target.value })} className="w-full px-4 py-2.5 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#17B5BD] text-gray-900 dark:text-white">
                    {EXPENSE_CATEGORIES.map((cat) => (
                      <option key={cat} value={cat}>{cat}</option>
                    ))}
                  </select>
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Notes (optional)</label>
                  <textarea value={formData.notes} onChange={(e) => setFormData({ ...formData, notes: e.target.value })} rows={2} className="w-full px-4 py-2.5 bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#17B5BD] text-gray-900 dark:text-white resize-none" />
                </div>
              </div>
              <div className="flex items-center justify-end gap-3 pt-2">
                <button type="button" onClick={handleClose} disabled={uploading} className="px-6 py-2.5 text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-xl transition-all font-medium">Cancel</button>
                <button type="submit" disabled={uploading} className="px-6 py-2.5 bg-gradient-to-r from-[#17B5BD] to-[#0d9488] text-white rounded-xl hover:shadow-xl hover:shadow-[#17B5BD]/30 transition-all font-medium disabled:opacity-50 flex items-center gap-2">
                  {uploading && <Loader className="animate-spin" size={16} />}
                  {uploading ? 'Saving...' : 'Save Expense'}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
