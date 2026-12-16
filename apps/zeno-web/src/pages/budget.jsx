import { useState, useEffect, useCallback } from 'react';

import api from '../services/api';
import AddBudgetModal from '../components/Addbudgetmodal';
import { usePreferences } from '../contexts/PreferencesContext';
import { formatCurrency as formatCurrencyUtil } from '../utils/formatters';
import { categoryColor } from '../constants/consoleTokens';
import { PageHeader, PrimaryButton, Icon, ScreenWrap } from '../components/console/ui';
import { ICONS } from '../constants/consoleIcons';

export default function Budget() {
  const { preferences } = usePreferences();
  const fmt = (a) => formatCurrencyUtil(a, preferences.currency);

  const [budgets, setBudgets] = useState([]);
  const [expenses, setExpenses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showAddModal, setShowAddModal] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [bRes, eRes] = await Promise.all([api.get('/budgets/'), api.get('/receipts/')]);
      setBudgets(Array.isArray(bRes.data) ? bRes.data : []);
      setExpenses(eRes.data?.receipts || []);
    } catch (e) {
      console.error('Error loading budgets:', e);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadData(); }, [loadData]);

  const spentFor = (category) => {
    if (!category) return 0;
    const norm = category.trim().toLowerCase();
    return expenses.filter((e) => e.category?.trim().toLowerCase() === norm).reduce((s, e) => s + parseFloat(e.amount || 0), 0);
  };

  const deleteBudget = async (id) => {
    if (!window.confirm('Delete this budget?')) return;
    try { await api.delete(`/budgets/${id}`); await loadData(); }
    catch { window.alert('Failed to delete budget.'); }
  };

  // Suggested budgets from real category spend (top 3), rounded up to $50
  const catTotals = {};
  expenses.forEach((e) => { const c = e.category || 'Other'; catTotals[c] = (catTotals[c] || 0) + parseFloat(e.amount || 0); });
  const suggestions = Object.entries(catTotals)
    .sort((a, b) => b[1] - a[1]).slice(0, 3)
    .map(([name, amt]) => ({ name, monthly: Math.max(50, Math.ceil(amt / 50) * 50) }));
  const fallbackSuggestions = [
    { name: 'Software & Subscriptions', monthly: 800 },
    { name: 'Meals & Entertainment', monthly: 400 },
    { name: 'Office Supplies', monthly: 150 },
  ];
  const chips = suggestions.length ? suggestions : fallbackSuggestions;

  const barColor = (pct) => (pct >= 100 ? '#F2616B' : pct >= 80 ? 'var(--warn)' : 'var(--acc)');

  return (
    <ScreenWrap>
      <PageHeader
        title="Budgets"
        subtitle="Set limits per category — Zeno tracks them against every receipt and bank charge."
        right={<PrimaryButton onClick={() => setShowAddModal(true)}><Icon path={ICONS.plus} size={13} width={2.4} />New budget</PrimaryButton>}
      />

      {loading ? (
        <div style={{ marginTop: 22, fontSize: 13, color: 'var(--sub)' }}>Loading…</div>
      ) : budgets.length === 0 ? (
        <div style={{ border: '1px dashed var(--chipbd)', borderRadius: 16, padding: '44px 24px', marginTop: 22, textAlign: 'center' }}>
          <div style={{ width: 44, height: 44, borderRadius: 12, background: 'var(--accSoft)', border: '1px solid var(--accBd)', display: 'inline-flex', alignItems: 'center', justifyContent: 'center' }}>
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--accTxt)" strokeWidth="1.8" strokeLinecap="round"><circle cx="12" cy="12" r="9" /><circle cx="12" cy="12" r="4.5" /><circle cx="12" cy="12" r="1" fill="var(--accTxt)" /></svg>
          </div>
          <div style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: 19, color: 'var(--hd)', marginTop: 14 }}>No budgets yet</div>
          <p style={{ fontSize: 13.5, color: 'var(--sub)', maxWidth: 400, margin: '8px auto 0' }}>Based on your spending, these are the limits Zeno would suggest:</p>
          <div style={{ display: 'flex', justifyContent: 'center', gap: 10, flexWrap: 'wrap', marginTop: 18 }}>
            {chips.map((c) => (
              <button key={c.name} type="button" onClick={() => setShowAddModal(true)} className="zc-hoverbd" style={{ display: 'inline-flex', alignItems: 'center', gap: 8, background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 10, padding: '9px 14px', fontWeight: 600, fontSize: 12.5, color: 'var(--b2)', cursor: 'pointer', fontFamily: 'inherit' }}>
                <span style={{ width: 7, height: 7, borderRadius: 2, background: categoryColor(c.name) }} />{c.name.split(' & ')[0]} · {fmt(c.monthly)}/mo
              </button>
            ))}
          </div>
          <div style={{ font: "500 11px 'JetBrains Mono',monospace", color: 'var(--mut)', marginTop: 18 }}>You&apos;ll get a nudge at 80% of any limit — nothing nags before that.</div>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill,minmax(280px,1fr))', gap: 14, marginTop: 22 }}>
          {budgets.map((b) => {
            const spent = spentFor(b.category);
            const limit = parseFloat(b.amount || 0);
            const pct = limit > 0 ? Math.min((spent / limit) * 100, 100) : 0;
            const rawPct = limit > 0 ? (spent / limit) * 100 : 0;
            return (
              <div key={b.id} style={{ background: 'var(--card)', border: '1px solid var(--cardbd)', borderRadius: 14, padding: '16px 18px' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontWeight: 700, fontSize: 13.5, color: 'var(--txt)' }}>
                    <span style={{ width: 8, height: 8, borderRadius: 3, background: categoryColor(b.category) }} />{b.category}
                  </span>
                  <button type="button" onClick={() => deleteBudget(b.id)} title="Delete" style={{ background: 'none', border: 'none', color: 'var(--mut)', cursor: 'pointer', padding: 2, display: 'flex' }}>
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14" /></svg>
                  </button>
                </div>
                <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', marginTop: 12 }}>
                  <span style={{ font: "700 15px 'JetBrains Mono',monospace", color: 'var(--hd)' }}>{fmt(spent)}</span>
                  <span style={{ font: "500 11.5px 'JetBrains Mono',monospace", color: 'var(--mut)' }}>of {fmt(limit)}</span>
                </div>
                <div style={{ height: 6, borderRadius: 4, background: 'var(--line)', marginTop: 10, overflow: 'hidden' }}>
                  <div style={{ height: '100%', borderRadius: 4, background: barColor(rawPct), width: `${pct}%` }} />
                </div>
                <div style={{ fontSize: 11.5, color: rawPct >= 80 ? barColor(rawPct) : 'var(--sub)', marginTop: 8, fontWeight: 600 }}>
                  {rawPct >= 100 ? 'Over budget' : rawPct >= 80 ? `${rawPct.toFixed(0)}% used — heads up` : `${rawPct.toFixed(0)}% used`}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {showAddModal && (
        <AddBudgetModal onClose={() => setShowAddModal(false)} onSuccess={() => { setShowAddModal(false); loadData(); }} />
      )}
    </ScreenWrap>
  );
}
