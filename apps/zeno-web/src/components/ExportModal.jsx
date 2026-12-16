import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';

import { accountAPI, exportAPI } from '../services/api';
import { downloadBlobResponse, datePresetRange } from '../utils/downloadExport';
import { EXPENSE_CATEGORIES } from '../constants/categories';
import { GhostButton, PrimaryButton } from './console/ui';

const FORMATS = [
  { id: 'xlsx', label: 'Excel', desc: '3 sheets — detail, summary, Schedule C', ext: 'xlsx' },
  { id: 'csv', label: 'CSV', desc: 'Import to QuickBooks or Google Sheets', ext: 'csv' },
  { id: 'pdf', label: 'PDF', desc: 'Print-ready report for your accountant', ext: 'pdf' },
];

const PRESETS = [
  { id: 'month', label: 'This month' },
  { id: 'quarter', label: 'This quarter' },
  { id: 'ytd', label: 'Year to date' },
  { id: 'all', label: 'All time' },
  { id: 'custom', label: 'Custom range' },
];

const overlay = {
  position: 'fixed',
  inset: 0,
  background: 'rgba(7, 33, 31, 0.45)',
  backdropFilter: 'blur(4px)',
  zIndex: 200,
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  padding: 20,
};

const panel = {
  width: 'min(520px, 100%)',
  background: 'var(--overlay)',
  border: '1px solid var(--cardbd)',
  borderRadius: 16,
  boxShadow: '0 28px 60px -24px rgba(7,33,31,.45)',
  padding: '22px 24px 20px',
};

export default function ExportModal({ onClose, defaultCategory = 'All' }) {
  const [format, setFormat] = useState('xlsx');
  const [preset, setPreset] = useState('ytd');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [category, setCategory] = useState(defaultCategory);
  const [loading, setLoading] = useState(false);
  const [isPro, setIsPro] = useState(null);

  useEffect(() => {
    accountAPI.plan()
      .then((res) => setIsPro(Boolean(res.data?.is_paid)))
      .catch(() => setIsPro(false));
  }, []);

  useEffect(() => {
    if (preset === 'custom') return;
    const range = datePresetRange(preset);
    setDateFrom(range.date_from || '');
    setDateTo(range.date_to || '');
  }, [preset]);

  const payload = useMemo(() => {
    const body = {};
    if (dateFrom) body.date_from = dateFrom;
    if (dateTo) body.date_to = dateTo;
    if (category && category !== 'All') body.category = category;
    return body;
  }, [dateFrom, dateTo, category]);

  const handleExport = async () => {
    if (!isPro) {
      toast.error('Exports are a Pro feature — upgrade from Settings or Pricing.');
      return;
    }
    setLoading(true);
    const fmt = FORMATS.find((f) => f.id === format);
    const toastId = toast.loading(`Preparing ${fmt?.label || 'export'}…`);
    try {
      const apiCall = format === 'xlsx' ? exportAPI.excel : format === 'csv' ? exportAPI.csv : exportAPI.pdf;
      const res = await apiCall(payload);
      await downloadBlobResponse(res, `zeno-expenses.${fmt?.ext || 'xlsx'}`);
      toast.success(`${fmt?.label} export downloaded`, { id: toastId });
      onClose();
    } catch (err) {
      const msg = err.response?.data?.message || err.message || 'Export failed';
      toast.error(msg, { id: toastId });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={overlay} onClick={onClose} role="presentation">
      <div style={panel} onClick={(e) => e.stopPropagation()} role="dialog" aria-labelledby="export-title">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12 }}>
          <div>
            <h2 id="export-title" style={{ margin: 0, fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: 20, color: 'var(--hd)' }}>
              Export expenses
            </h2>
            <p style={{ margin: '6px 0 0', fontSize: 13.5, color: 'var(--sub)', lineHeight: 1.5 }}>
              Schedule C mapping, category summary, and signed receipt links (Excel/CSV).
            </p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close" style={{ background: 'none', border: 'none', color: 'var(--mut)', fontSize: 22, cursor: 'pointer', lineHeight: 1 }}>×</button>
        </div>

        {isPro === false && (
          <div style={{ marginTop: 14, padding: '12px 14px', borderRadius: 10, background: 'rgba(14,140,128,.08)', border: '1px solid rgba(14,140,128,.22)', fontSize: 13, color: 'var(--txt)' }}>
            Excel and PDF exports are included with <strong>Zeno Tax ($29/mo)</strong>. CSV is always free.{' '}
            <Link to="/pricing" style={{ color: 'var(--accTxt)', fontWeight: 600 }}>Upgrade →</Link>
          </div>
        )}

        <div style={{ marginTop: 18 }}>
          <div style={{ font: "600 10px 'JetBrains Mono',monospace", letterSpacing: '.12em', textTransform: 'uppercase', color: 'var(--mut)', marginBottom: 8 }}>Format</div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8 }}>
            {FORMATS.map((f) => {
              const active = format === f.id;
              return (
                <button
                  key={f.id}
                  type="button"
                  onClick={() => setFormat(f.id)}
                  style={{
                    textAlign: 'left',
                    padding: '10px 12px',
                    borderRadius: 10,
                    border: `1px solid ${active ? 'var(--accD)' : 'var(--chipbd)'}`,
                    background: active ? 'rgba(14,140,128,.1)' : 'var(--chip)',
                    cursor: 'pointer',
                    fontFamily: 'inherit',
                  }}
                >
                  <div style={{ fontWeight: 700, fontSize: 13, color: active ? 'var(--accTxt)' : 'var(--txt)' }}>{f.label}</div>
                  <div style={{ fontSize: 11, color: 'var(--sub)', marginTop: 4, lineHeight: 1.35 }}>{f.desc}</div>
                </button>
              );
            })}
          </div>
        </div>

        <div style={{ marginTop: 18 }}>
          <div style={{ font: "600 10px 'JetBrains Mono',monospace", letterSpacing: '.12em', textTransform: 'uppercase', color: 'var(--mut)', marginBottom: 8 }}>Date range</div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {PRESETS.map((p) => {
              const active = preset === p.id;
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setPreset(p.id)}
                  style={{
                    fontWeight: 600,
                    fontSize: 12,
                    color: active ? 'var(--onAcc)' : 'var(--sub)',
                    background: active ? 'var(--accD)' : 'var(--chip)',
                    border: `1px solid ${active ? 'var(--accD)' : 'var(--chipbd)'}`,
                    padding: '6px 11px',
                    borderRadius: 8,
                    cursor: 'pointer',
                    fontFamily: 'inherit',
                  }}
                >
                  {p.label}
                </button>
              );
            })}
          </div>
          {preset === 'custom' && (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginTop: 10 }}>
              <label style={{ fontSize: 12, color: 'var(--sub)' }}>
                From
                <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} style={{ display: 'block', width: '100%', marginTop: 4, padding: '8px 10px', borderRadius: 8, border: '1px solid var(--chipbd)', background: 'var(--chip)', color: 'var(--txt)', fontFamily: 'inherit' }} />
              </label>
              <label style={{ fontSize: 12, color: 'var(--sub)' }}>
                To
                <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} style={{ display: 'block', width: '100%', marginTop: 4, padding: '8px 10px', borderRadius: 8, border: '1px solid var(--chipbd)', background: 'var(--chip)', color: 'var(--txt)', fontFamily: 'inherit' }} />
              </label>
            </div>
          )}
        </div>

        <div style={{ marginTop: 18 }}>
          <div style={{ font: "600 10px 'JetBrains Mono',monospace", letterSpacing: '.12em', textTransform: 'uppercase', color: 'var(--mut)', marginBottom: 8 }}>Category</div>
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            style={{ width: '100%', padding: '9px 11px', borderRadius: 9, border: '1px solid var(--chipbd)', background: 'var(--chip)', color: 'var(--txt)', fontFamily: 'inherit', fontSize: 13 }}
          >
            <option value="All">All categories</option>
            {EXPENSE_CATEGORIES.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 22 }}>
          <GhostButton onClick={onClose}>Cancel</GhostButton>
          <PrimaryButton onClick={handleExport} disabled={loading || isPro === false}>
            {loading ? 'Exporting…' : 'Download export'}
          </PrimaryButton>
        </div>
      </div>
    </div>
  );
}
