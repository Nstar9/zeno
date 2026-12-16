import { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';

import api from '../services/api';
import ReceiptUploader from '../components/ReceiptUploader';
import AddExpenseModal from '../components/AddExpenseModal';
import EditExpenseModal from '../components/EditExpenseModal';
import { usePreferences } from '../contexts/PreferencesContext';
import { useTheme } from '../contexts/ThemeContext';
import { formatCurrency as formatCurrencyUtil, formatLongDate } from '../utils/formatters';
import { categoryStyle, confidenceColor } from '../constants/consoleTokens';
import { PageHeader, ScreenWrap, PrimaryButton } from '../components/console/ui';
import ExportModal from '../components/ExportModal';
import { cardBase, monoLabel } from '../components/console/styles';

export default function Expenses() {
  const { preferences } = usePreferences();
  const { isDark } = useTheme();
  const fmt = (a) => formatCurrencyUtil(a, preferences.currency);
  const [searchParams, setSearchParams] = useSearchParams();

  const [expenses, setExpenses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedCategory, setSelectedCategory] = useState('All');
  const [showUploadModal, setShowUploadModal] = useState(false);
  const [showAddModal, setShowAddModal] = useState(false);
  const [editingExpense, setEditingExpense] = useState(null);
  const [showExport, setShowExport] = useState(false);

  const fetchExpenses = async () => {
    try {
      setLoading(true);
      const res = await api.get('/receipts/');
      setExpenses(res.data.receipts || []);
    } catch (e) {
      console.error('Error fetching expenses:', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchExpenses(); }, []);

  // header buttons in the shell open the modals via ?add / ?upload
  useEffect(() => {
    if (searchParams.get('add') === '1') { setShowAddModal(true); searchParams.delete('add'); setSearchParams(searchParams, { replace: true }); }
    if (searchParams.get('upload') === '1') { setShowUploadModal(true); searchParams.delete('upload'); setSearchParams(searchParams, { replace: true }); }
  }, [searchParams, setSearchParams]);

  const handleOptimisticReceipt = (receiptData, tempId) => {
    if (!receiptData) { if (tempId) setExpenses((p) => p.filter((e) => e.id !== tempId)); return; }
    setExpenses((prev) => {
      if (tempId) return prev.map((e) => (e.id === tempId ? { ...receiptData, id: receiptData.id || tempId } : e));
      if (prev.some((e) => e.id === receiptData.id)) return prev;
      return [receiptData, ...prev];
    });
  };

  const now = new Date();
  const monthTotal = expenses.reduce((sum, e) => {
    const d = e.transaction_date ? new Date(e.transaction_date) : null;
    return d && d.getMonth() === now.getMonth() && d.getFullYear() === now.getFullYear()
      ? sum + parseFloat(e.amount || 0) : sum;
  }, 0);
  const trackedTotal = expenses.reduce((s, e) => s + parseFloat(e.amount || 0), 0);

  // filter chips from the categories actually present
  const presentCats = [...new Set(expenses.map((e) => e.category || 'Other'))];
  const chips = ['All', ...presentCats];
  const filtered = selectedCategory === 'All' ? expenses : expenses.filter((e) => (e.category || 'Other') === selectedCategory);

  const confPct = (e) => {
    const c = e.extraction_confidence;
    if (c === null || c === undefined) return null;
    return Math.round(parseFloat(c) * 100);
  };

  const gridCols = '34px minmax(0,1.5fr) minmax(0,1.1fr) minmax(0,.9fr) minmax(0,.8fr) auto';

  return (
    <ScreenWrap>
      <PageHeader
        title="Expenses"
        subtitle={`${expenses.length} receipt${expenses.length === 1 ? '' : 's'} · ${fmt(trackedTotal)} tracked · ${fmt(monthTotal)} this month`}
        right={
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <PrimaryButton onClick={() => setShowExport(true)}>Export</PrimaryButton>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            {chips.map((c) => {
              const active = selectedCategory === c;
              return (
                <button key={c} type="button" onClick={() => setSelectedCategory(c)} style={{ fontWeight: 600, fontSize: 12, color: active ? 'var(--onAcc)' : 'var(--sub)', background: active ? 'var(--accD)' : 'var(--chip)', border: `1px solid ${active ? 'var(--accD)' : 'var(--chipbd)'}`, padding: '6px 12px', borderRadius: 8, cursor: 'pointer', fontFamily: 'inherit' }}>{c === 'All' ? 'All' : c.replace(' & ', ' & ').split(' & ')[0]}</button>
              );
            })}
            </div>
          </div>
        }
      />

      <div style={{ ...cardBase, marginTop: 20, overflow: 'hidden' }}>
        <div style={{ display: 'grid', gridTemplateColumns: gridCols, gap: 14, padding: '11px 20px', borderBottom: '1px solid var(--cardbd)', ...monoLabel, letterSpacing: '.13em', fontSize: 9.5 }}>
          <span /><span>Vendor</span><span>Category</span><span>Date</span><span>Confidence</span><span style={{ textAlign: 'right' }}>Amount</span>
        </div>

        {loading && <div style={{ padding: '18px 20px', fontSize: 13, color: 'var(--sub)' }}>Loading…</div>}
        {!loading && filtered.length === 0 && <div style={{ padding: '18px 20px', fontSize: 13, color: 'var(--sub)' }}>No expenses{selectedCategory !== 'All' ? ` in ${selectedCategory}` : ' yet — upload your first receipt'}.</div>}

        {filtered.map((e) => {
          const cs = categoryStyle(e.category || 'Other', isDark);
          const pct = confPct(e);
          // A receipt exists before it has been read (utils/tasks.py). Showing
          // "Unknown / Other / $0" for one is worse than saying what is
          // actually happening.
          const reading = e.processing_status === 'pending' || e.processing_status === 'processing' || e.isPending;
          const unread = e.processing_status === 'failed';
          return (
            <div key={e.id} className="zc-row" onClick={() => setEditingExpense(e)} style={{ display: 'grid', gridTemplateColumns: gridCols, alignItems: 'center', gap: 14, padding: '12px 20px', borderBottom: '1px solid var(--line2)', cursor: 'pointer' }}>
              <span style={{ width: 30, height: 30, borderRadius: 9, background: cs.tint, border: `1px solid ${cs.line}`, display: 'flex', alignItems: 'center', justifyContent: 'center', font: "700 10px 'JetBrains Mono',monospace", color: cs.color }}>{cs.tag}</span>
              <span style={{ fontWeight: 600, fontSize: 13.5, color: reading || unread ? 'var(--sub)' : 'var(--txt)', fontStyle: reading ? 'italic' : 'normal', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                {reading ? 'Reading receipt…' : unread ? 'Needs details' : (e.vendor_name || 'Unknown')}
              </span>
              <span style={{ minWidth: 0, overflow: 'hidden' }}>
                {reading ? (
                  <span style={{ display: 'inline-block', width: 74, height: 21, borderRadius: 6, background: 'var(--line2)' }} />
                ) : unread ? (
                  <span style={{ display: 'inline-block', fontWeight: 600, fontSize: 11.5, color: '#B4791A', background: 'rgba(214,158,46,.12)', border: '1px solid rgba(214,158,46,.28)', padding: '3px 9px', borderRadius: 6 }}>Add details</span>
                ) : (
                  <span style={{ display: 'inline-block', maxWidth: '100%', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', fontWeight: 600, fontSize: 11.5, color: cs.color, background: cs.tint, border: `1px solid ${cs.line}`, padding: '3px 9px', borderRadius: 6 }}>{e.category || 'Other'}</span>
                )}
              </span>
              <span style={{ font: "500 11.5px 'JetBrains Mono',monospace", color: 'var(--mut)' }}>{e.transaction_date ? formatLongDate(e.transaction_date) : '—'}</span>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, font: "600 11px 'JetBrains Mono',monospace", color: confidenceColor(pct, isDark) }}>
                {reading || unread ? <span style={{ color: 'var(--mut)' }}>—</span> : (
                  <>
                    <span style={{ width: 5, height: 5, borderRadius: '50%', background: confidenceColor(pct, isDark) }} />{pct === null ? '—' : `${pct}%`}
                  </>
                )}
              </span>
              <span style={{ font: "600 13.5px 'JetBrains Mono',monospace", color: e.amount == null ? 'var(--mut)' : 'var(--txt)', textAlign: 'right' }}>{e.amount == null ? '—' : fmt(e.amount)}</span>
            </div>
          );
        })}
      </div>

      {showUploadModal && (
        <ReceiptUploader onClose={() => setShowUploadModal(false)} onSuccess={() => { setShowUploadModal(false); fetchExpenses(); }} onOptimisticAdd={handleOptimisticReceipt} />
      )}
      {showAddModal && (
        <AddExpenseModal onClose={() => setShowAddModal(false)} onSuccess={() => { setShowAddModal(false); fetchExpenses(); }} />
      )}
      {editingExpense && (
        <EditExpenseModal expense={editingExpense} onClose={() => setEditingExpense(null)} onSuccess={fetchExpenses} />
      )}
      {showExport && (
        <ExportModal onClose={() => setShowExport(false)} defaultCategory={selectedCategory} />
      )}
    </ScreenWrap>
  );
}
