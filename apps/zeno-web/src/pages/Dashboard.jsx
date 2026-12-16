import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

import api from '../services/api';
import { usePreferences } from '../contexts/PreferencesContext';
import { useTheme } from '../contexts/ThemeContext';
import { getUser } from '../utils/auth';
import { formatCurrency as formatCurrencyUtil, formatLongDate } from '../utils/formatters';
import EmailForwardPanel from '../components/EmailForwardPanel';
import CashRunwayPanel from '../components/CashRunwayPanel';
import { accountAPI } from '../services/api';
import { categoryStyle, categoryColor } from '../constants/consoleTokens';
import { ICONS } from '../constants/consoleIcons';
import { PageHeader, Card, CardTitle, Icon, LinkBtn, ScreenWrap } from '../components/console/ui';
import { cardBase, monoLabel } from '../components/console/styles';

const emptyDeductions = {
  year: new Date().getFullYear(),
  potential_deductions: 0,
  estimated_tax_set_aside: 0,
  needs_review_count: 0,
};

export default function Dashboard() {
  const navigate = useNavigate();
  const { preferences } = usePreferences();
  const { isDark } = useTheme();
  const fmt = (a) => formatCurrencyUtil(a, preferences.currency);

  const [stats, setStats] = useState({ totalReceipts: 0, totalAmount: 0, monthlyAmount: 0, averageAmount: 0 });
  const [deductions, setDeductions] = useState(emptyDeductions);
  const [unmatched, setUnmatched] = useState(0);
  const [recent, setRecent] = useState([]);
  const [allReceipts, setAllReceipts] = useState([]);
  const [isPro, setIsPro] = useState(false);
  const [runway, setRunway] = useState(null);

  useEffect(() => {
    (async () => {
      try {
        const [statsRes, recentRes, allRes, dedRes, unmatchedRes, runwayRes] = await Promise.all([
          api.get('/stats/summary'),
          api.get('/receipts/?limit=5'),
          api.get('/receipts/?limit=100'),
          api.get('/stats/deductions'),
          api.get('/bank/transactions', { params: { status: 'unmatched', limit: 200 } }).catch(() => null),
          api.get('/stats/runway').catch(() => null),
        ]);
        const s = statsRes.data || {};
        setStats({
          totalReceipts: s.total_receipts || 0,
          totalAmount: s.total_spending || 0,
          monthlyAmount: s.month_spending || 0,
          averageAmount: s.average_amount || 0,
        });
        setRecent(recentRes.data?.receipts || []);
        setAllReceipts(allRes.data?.receipts || []);
        setDeductions({ ...emptyDeductions, ...(dedRes.data || {}) });
        setUnmatched(unmatchedRes?.data?.transactions?.length || 0);
        setRunway(runwayRes?.data || null);
        accountAPI.plan()
          .then((res) => setIsPro(Boolean(res.data?.is_paid)))
          .catch(() => {});
      } catch (e) {
        console.error('Dashboard load failed', e);
      }
    })();
  }, []);

  // ── derived ──
  const categoryTotals = {};
  allReceipts.forEach((r) => {
    const c = r.category || 'Other';
    categoryTotals[c] = (categoryTotals[c] || 0) + parseFloat(r.amount || 0);
  });
  const catTotalSum = Object.values(categoryTotals).reduce((a, b) => a + b, 0) || 1;
  const cats = Object.entries(categoryTotals)
    .map(([name, amount]) => ({ name, amount, pct: (amount / catTotalSum) * 100 }))
    .sort((a, b) => b.amount - a.amount)
    .slice(0, 5);

  const week = (() => {
    const totals = {};
    allReceipts.forEach((r) => {
      if (r.transaction_date) {
        const key = String(r.transaction_date).slice(0, 10);
        totals[key] = (totals[key] || 0) + parseFloat(r.amount || 0);
      }
    });
    const days = [];
    for (let i = 6; i >= 0; i--) {
      const d = new Date();
      d.setDate(d.getDate() - i);
      const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
      days.push({ day: d.toLocaleDateString('en-US', { weekday: 'short' }).toUpperCase(), amount: totals[key] || 0 });
    }
    return days;
  })();
  const weekMax = Math.max(...week.map((w) => w.amount), 1);
  const weekSum = week.reduce((a, w) => a + w.amount, 0);

  const sparkPoints = (() => {
    const vals = week.map((w) => w.amount);
    const max = Math.max(...vals, 1);
    return vals.map((v, i) => `${(i / (vals.length - 1)) * 120} ${22 - (v / max) * 20}`).join(' L ');
  })();

  const firstName = ((getUser()?.full_name || getUser()?.name || 'there').trim().split(' ')[0]) || 'there';
  const hour = new Date().getHours();
  const greeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
  const now = new Date();
  const dateLabel = now.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' })
    .replace(/,/g, ' ·').toUpperCase();
  const todayLong = formatLongDate(now.toISOString().slice(0, 10));

  return (
    <ScreenWrap>
      <PageHeader
        title={`${greeting}, ${firstName}`}
        subtitle={
          <>Your books are current through <b style={{ color: 'var(--txt)' }}>{todayLong}</b>
            {unmatched > 0 ? <> — {unmatched} bank charge{unmatched === 1 ? '' : 's'} still need receipts.</> : <> — everything is matched.</>}
          </>
        }
        right={<span style={monoLabel}>{dateLabel}</span>}
      />

      {/* KPI cards */}
      <div className="zc-kpigrid" style={{ display: 'grid', gridTemplateColumns: 'repeat(4,minmax(0,1fr))', gap: 14, marginTop: 22 }}>
        <div style={{ ...cardBase, padding: '16px 18px', minWidth: 0 }}>
          <div style={monoLabel}>This month</div>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: 9, marginTop: 9 }}>
            <span style={kpiNum}>{fmt(stats.monthlyAmount)}</span>
          </div>
          <svg viewBox="0 0 120 26" style={{ width: '100%', height: 26, marginTop: 8, display: 'block' }}>
            <path d={`M ${sparkPoints}`} fill="none" stroke="var(--acc)" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </div>

        <div style={{ ...cardBase, padding: '16px 18px', minWidth: 0 }}>
          <div style={monoLabel}>Total tracked</div>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: 9, marginTop: 9 }}>
            <span style={kpiNum}>{fmt(stats.totalAmount)}</span>
          </div>
          <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 10 }}>
            {stats.totalReceipts} receipts · avg <span style={{ color: 'var(--txt)', fontWeight: 600 }}>{fmt(stats.averageAmount)}</span>
          </div>
        </div>

        <div style={{ ...cardBase, padding: '16px 18px', minWidth: 0 }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span style={monoLabel}>Potential deductions</span>
            <span style={{ font: "600 9px 'JetBrains Mono',monospace", color: 'var(--accTxt)', background: 'var(--accSoft)', border: '1px solid var(--accBd)', padding: '2px 6px', borderRadius: 5 }}>{deductions.year}</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: 9, marginTop: 9 }}>
            <span style={{ ...kpiNum, color: 'var(--accTxt)' }}>{fmt(deductions.potential_deductions)}</span>
          </div>
          <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 10 }} title={deductions.disclaimer}>
            <span style={{ color: 'var(--txt)', fontWeight: 600 }}>{fmt(deductions.estimated_tax_set_aside)}</span> estimated set-aside
            {deductions.set_aside_rate ? ` at ${Math.round(deductions.set_aside_rate * 100)}%` : ''}
            {' · '}
            <span
              role="button"
              tabIndex={0}
              onClick={(e) => { e.stopPropagation(); navigate('/tax'); }}
              onKeyDown={(e) => { if (e.key === 'Enter') { e.stopPropagation(); navigate('/tax'); } }}
              style={{ color: 'var(--accTxt)', fontWeight: 600, cursor: 'pointer' }}
            >
              see the working
            </span>
          </div>
        </div>

        <button type="button" onClick={() => navigate('/banks')} className="zc-hoverbd-red" style={{ background: 'rgba(242,97,107,.05)', border: '1px solid rgba(242,97,107,.25)', borderRadius: 14, padding: '16px 18px', textAlign: 'left', minWidth: 0, fontFamily: 'inherit', cursor: 'pointer' }}>
          <div style={{ ...monoLabel, color: 'var(--redSub)' }}>Missing receipts</div>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: 9, marginTop: 9 }}>
            <span style={{ ...kpiNum, color: '#F2616B' }}>{unmatched}</span>
            <span style={{ fontSize: 12, color: 'var(--redSub)' }}>charge{unmatched === 1 ? '' : 's'}</span>
          </div>
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontWeight: 600, fontSize: 12, color: '#F2616B', marginTop: 10 }}>
            Review now <Icon path={ICONS.arrow} size={12} width={2.4} />
          </div>
        </button>
      </div>

      <div style={{ marginTop: 14 }}>
        <CashRunwayPanel runway={runway} />
      </div>

      <div style={{ marginTop: 14 }}>
        <EmailForwardPanel compact isPro={isPro} />
      </div>

      {/* category bars + week + ask */}
      <div className="zc-2col" style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1.55fr) minmax(0,1fr)', gap: 14, marginTop: 14 }}>
        <Card>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <CardTitle>Spending by category</CardTitle>
            <LinkBtn onClick={() => navigate('/analytics')}>Analytics →</LinkBtn>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 13, marginTop: 16 }}>
            {cats.length === 0 && <div style={{ fontSize: 13, color: 'var(--sub)' }}>No spending tracked yet.</div>}
            {cats.map((c) => (
              <div key={c.name}>
                <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 10 }}>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontWeight: 600, fontSize: 13, color: 'var(--b2)' }}>
                    <span style={{ width: 8, height: 8, borderRadius: 3, background: categoryColor(c.name) }} />{c.name}
                  </span>
                  <span style={{ font: "600 12px 'JetBrains Mono',monospace", color: 'var(--txt)' }}>{fmt(c.amount)}<span style={{ color: 'var(--mut)' }}> · {c.pct.toFixed(1)}%</span></span>
                </div>
                <div style={{ height: 5, borderRadius: 4, background: 'var(--line)', marginTop: 7, overflow: 'hidden' }}>
                  <div style={{ height: '100%', borderRadius: 4, background: categoryColor(c.name), width: `${c.pct}%` }} />
                </div>
              </div>
            ))}
          </div>
        </Card>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <Card style={{ flex: 1 }}>
            <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between' }}>
              <CardTitle>This week</CardTitle>
              <span style={{ font: "600 12px 'JetBrains Mono',monospace", color: 'var(--sub)' }}>Σ {fmt(weekSum)}</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'flex-end', gap: 8, height: 96, marginTop: 16 }}>
              {week.map((w, i) => {
                const h = Math.max((w.amount / weekMax) * 100, 3);
                const peak = w.amount === weekMax && w.amount > 0;
                return (
                  <div key={i} style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6, height: '100%', justifyContent: 'flex-end' }}>
                    <div style={{ width: '100%', borderRadius: '5px 5px 2px 2px', background: peak ? 'var(--acc)' : 'rgba(45,212,191,.35)', height: `${h}%`, minHeight: 3 }} />
                    <span style={{ font: "600 9px 'JetBrains Mono',monospace", color: 'var(--mut)' }}>{w.day}</span>
                  </div>
                );
              })}
            </div>
          </Card>

          <button type="button" onClick={() => navigate('/ask')} className="zc-hoverbd-acc" style={{ background: 'linear-gradient(140deg,rgba(45,212,191,.1),rgba(14,140,128,.05))', border: '1px solid var(--accBd)', borderRadius: 14, padding: '15px 18px', textAlign: 'left', fontFamily: 'inherit', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 12 }}>
            <Icon path={ICONS.ask} size={18} stroke="var(--accTxt)" />
            <div style={{ flex: 1 }}>
              <div style={{ fontWeight: 700, fontSize: 13, color: 'var(--txt)' }}>Ask Zeno</div>
              <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 2 }}>&quot;How much can I spend on vacation?&quot;</div>
            </div>
            <Icon path={ICONS.arrow} size={14} stroke="var(--sub)" width={2} />
          </button>
        </div>
      </div>

      {/* recent activity */}
      <div style={{ ...cardBase, marginTop: 14, overflow: 'hidden' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '15px 20px', borderBottom: '1px solid var(--line)' }}>
          <CardTitle>Recent activity</CardTitle>
          <LinkBtn onClick={() => navigate('/expenses')}>View all →</LinkBtn>
        </div>
        {recent.length === 0 && <div style={{ padding: '18px 20px', fontSize: 13, color: 'var(--sub)' }}>No receipts yet — upload your first one.</div>}
        {recent.map((r, i) => {
          const cs = categoryStyle(r.category || 'Other', isDark);
          return (
            <div key={r.id || i} className="zc-row" style={{ display: 'grid', gridTemplateColumns: '34px minmax(0,1.4fr) minmax(0,1fr) minmax(0,1fr) auto', alignItems: 'center', gap: 14, padding: '11px 20px', borderBottom: '1px solid var(--line2)' }}>
              <span style={{ width: 30, height: 30, borderRadius: 9, background: cs.tint, border: `1px solid ${cs.line}`, display: 'flex', alignItems: 'center', justifyContent: 'center', font: "700 10px 'JetBrains Mono',monospace", color: cs.color }}>{cs.tag}</span>
              <span style={{ fontWeight: 600, fontSize: 13.5, color: 'var(--txt)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{r.vendor_name || 'Unknown'}</span>
              <span style={{ fontSize: 12.5, color: 'var(--sub)' }}>{r.category || 'Other'}</span>
              <span style={{ font: "500 11.5px 'JetBrains Mono',monospace", color: 'var(--mut)' }}>{r.transaction_date ? formatLongDate(r.transaction_date) : '—'}</span>
              <span style={{ font: "600 13.5px 'JetBrains Mono',monospace", color: 'var(--txt)', textAlign: 'right' }}>{fmt(r.amount)}</span>
            </div>
          );
        })}
      </div>
    </ScreenWrap>
  );
}

const kpiNum = { fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: 'clamp(19px,1.8vw,26px)', letterSpacing: '-.02em', color: 'var(--hd)' };
