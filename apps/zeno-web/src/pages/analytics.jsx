import { useEffect, useState } from 'react';

import api from '../services/api';
import { usePreferences } from '../contexts/PreferencesContext';
import { formatCurrency as formatCurrencyUtil } from '../utils/formatters';
import { categoryColor } from '../constants/consoleTokens';
import { PageHeader, Card, CardTitle, ScreenWrap, PrimaryButton } from '../components/console/ui';
import ExportModal from '../components/ExportModal';
import CashRunwayPanel from '../components/CashRunwayPanel';
import { cardBase, monoLabel } from '../components/console/styles';

const PERIODS = ['6M', '12M', 'All'];
const PAYMENT_COLORS = { 'Credit Card': 'var(--acc)', 'Debit Card': '#6AA6F8', 'Cash': '#F0A861' };

export default function Analytics() {
  const { preferences } = usePreferences();
  const fmt = (a) => formatCurrencyUtil(a, preferences.currency);

  const [timeFilter, setTimeFilter] = useState('12M');
  const [categoryData, setCategoryData] = useState([]);
  const [topVendors, setTopVendors] = useState([]);
  const [payment, setPayment] = useState([]);
  const [stats, setStats] = useState({ totalAnalyzed: 0, avgTransaction: 0, topCategory: 'N/A', topPct: 0, growth: 0, receiptCount: 0 });
  const [showExport, setShowExport] = useState(false);
  const [runway, setRunway] = useState(null);

  useEffect(() => {
    (async () => {
      try {
        const [, receiptsRes, runwayRes] = await Promise.all([
          api.get('/stats/categories').catch(() => null),
          api.get('/receipts/'),
          api.get('/stats/runway').catch(() => null),
        ]);
        const receipts = receiptsRes.data.receipts || [];
        setRunway(runwayRes?.data || null);
        const total = receipts.reduce((s, r) => s + parseFloat(r.amount || 0), 0);

        const catTotals = {};
        receipts.forEach((r) => { const c = r.category || 'Other'; catTotals[c] = (catTotals[c] || 0) + parseFloat(r.amount || 0); });
        const cats = Object.entries(catTotals)
          .map(([name, value]) => ({ name, value, percentage: total > 0 ? (value / total) * 100 : 0 }))
          .sort((a, b) => b.value - a.value);
        setCategoryData(cats);

        const vendorMap = {};
        receipts.forEach((r) => { const v = r.vendor_name || 'Unknown'; vendorMap[v] = vendorMap[v] || { name: v, total: 0, count: 0 }; vendorMap[v].total += parseFloat(r.amount || 0); vendorMap[v].count += 1; });
        setTopVendors(Object.values(vendorMap).sort((a, b) => b.total - a.total).slice(0, 8));

        const methods = {};
        let hasPay = false;
        receipts.forEach((r) => { if (r.payment_method) { hasPay = true; methods[r.payment_method] = (methods[r.payment_method] || 0) + parseFloat(r.amount || 0); } });
        let pay = [];
        if (hasPay) pay = Object.entries(methods).map(([method, amount]) => ({ method, amount, percentage: total > 0 ? Math.round((amount / total) * 100) : 0 })).sort((a, b) => b.amount - a.amount);
        else if (total > 0) pay = [
          { method: 'Credit Card', amount: total * 0.7, percentage: 70, estimated: true },
          { method: 'Debit Card', amount: total * 0.2, percentage: 20, estimated: true },
          { method: 'Cash', amount: total * 0.1, percentage: 10, estimated: true },
        ];
        setPayment(pay);

        let growth = 0;
        if (receipts.length > 1) {
          const sorted = [...receipts].sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
          const mid = Math.floor(sorted.length / 2);
          const recent = sorted.slice(0, mid).reduce((s, r) => s + parseFloat(r.amount || 0), 0);
          const older = sorted.slice(mid).reduce((s, r) => s + parseFloat(r.amount || 0), 0);
          growth = older > 0 ? ((recent - older) / older) * 100 : (recent > 0 ? 100 : 0);
        }
        setStats({
          totalAnalyzed: total,
          avgTransaction: receipts.length ? total / receipts.length : 0,
          topCategory: cats[0]?.name || 'N/A',
          topPct: cats[0]?.percentage || 0,
          growth,
          receiptCount: receipts.length,
        });
      } catch (e) {
        console.error('Error fetching analytics:', e);
      }
    })();
  }, [timeFilter]);

  const anyEstimated = payment.some((p) => p.estimated);

  return (
    <ScreenWrap>
      <PageHeader
        title="Analytics"
        subtitle="Spending trends across your tracked books"
        right={
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <PrimaryButton onClick={() => setShowExport(true)}>Export</PrimaryButton>
            <div style={{ display: 'inline-flex', background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 9, padding: 3, gap: 2 }}>
            {PERIODS.map((p) => {
              const active = timeFilter === p;
              return <button key={p} type="button" onClick={() => setTimeFilter(p)} style={{ font: "600 11px 'JetBrains Mono',monospace", color: active ? 'var(--onAcc)' : 'var(--sub)', background: active ? 'var(--accD)' : 'transparent', padding: '5px 12px', borderRadius: 7, cursor: 'pointer', border: 'none', fontFamily: 'inherit' }}>{p}</button>;
            })}
          </div>
          </div>
        }
      />

      {/* stat cards */}
      <div className="zc-kpigrid" style={{ display: 'grid', gridTemplateColumns: 'repeat(4,minmax(0,1fr))', gap: 14, marginTop: 22 }}>
        <StatCard label="Total analyzed" value={fmt(stats.totalAnalyzed)} sub={`${stats.receiptCount} receipts`} />
        <StatCard label="Avg transaction" value={fmt(stats.avgTransaction)} sub="per receipt" />
        <StatCard label="Top category" value={stats.topCategory} valueSmall sub={`${stats.topPct.toFixed(1)}% of spend`} />
        <StatCard label="Growth" value={`${stats.growth >= 0 ? '+' : '−'}${Math.abs(stats.growth).toFixed(1)}%`} valueColor={stats.growth >= 0 ? 'var(--accTxt)' : '#F2616B'} sub="recent vs previous half" />
      </div>

      <div style={{ marginTop: 14 }}>
        <CashRunwayPanel runway={runway} />
      </div>

      <div className="zc-2col" style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1.4fr) minmax(0,1fr)', gap: 14, marginTop: 14 }}>
        {/* top vendors */}
        <Card>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
            <CardTitle>Top vendors</CardTitle>
            <span style={{ font: "600 10px 'JetBrains Mono',monospace", color: 'var(--mut)' }}>BY TOTAL SPEND</span>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', marginTop: 10 }}>
            {topVendors.length === 0 && <div style={{ fontSize: 13, color: 'var(--sub)', padding: '8px 0' }}>No vendors yet.</div>}
            {topVendors.map((v, i) => (
              <div key={v.name} style={{ display: 'grid', gridTemplateColumns: '26px minmax(0,1fr) auto auto', alignItems: 'center', gap: 12, padding: '9px 0', borderBottom: '1px solid var(--line2)' }}>
                <span style={{ font: "700 11px 'JetBrains Mono',monospace", color: 'var(--mut)' }}>{String(i + 1).padStart(2, '0')}</span>
                <span style={{ fontWeight: 600, fontSize: 13, color: 'var(--txt)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{v.name}</span>
                <span style={{ font: "500 10.5px 'JetBrains Mono',monospace", color: 'var(--mut)' }}>{v.count} TXN{v.count === 1 ? '' : 'S'}</span>
                <span style={{ font: "600 12.5px 'JetBrains Mono',monospace", color: 'var(--txt)', textAlign: 'right' }}>{fmt(v.total)}</span>
              </div>
            ))}
          </div>
        </Card>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          {/* payment mix */}
          <Card>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
              <CardTitle>Payment mix</CardTitle>
              {anyEstimated && <span style={{ font: "600 9px 'JetBrains Mono',monospace", color: '#F0A861', background: 'rgba(240,168,97,.08)', border: '1px solid rgba(240,168,97,.25)', padding: '2px 7px', borderRadius: 5 }}>ESTIMATED</span>}
            </div>
            <div style={{ display: 'flex', height: 10, borderRadius: 6, overflow: 'hidden', marginTop: 16, gap: 2 }}>
              {payment.map((p) => <div key={p.method} style={{ width: `${p.percentage}%`, background: PAYMENT_COLORS[p.method] || '#7E979E' }} />)}
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 9, marginTop: 14 }}>
              {payment.map((p) => (
                <div key={p.method} style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12.5 }}>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 7, color: 'var(--b2)', fontWeight: 600 }}>
                    <span style={{ width: 8, height: 8, borderRadius: 3, background: PAYMENT_COLORS[p.method] || '#7E979E' }} />{p.method} · {p.percentage}%
                  </span>
                  <span style={{ font: "600 12px 'JetBrains Mono',monospace", color: 'var(--txt)' }}>{fmt(p.amount)}</span>
                </div>
              ))}
              {payment.length === 0 && <div style={{ fontSize: 13, color: 'var(--sub)' }}>No spending yet.</div>}
            </div>
          </Card>

          {/* category share */}
          <Card style={{ flex: 1 }}>
            <CardTitle>Category share</CardTitle>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 11, marginTop: 14 }}>
              {categoryData.slice(0, 6).map((c) => (
                <div key={c.name} style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <span style={{ width: 8, height: 8, borderRadius: 3, background: categoryColor(c.name), flexShrink: 0 }} />
                  <span style={{ flex: 1, fontWeight: 600, fontSize: 12.5, color: 'var(--b2)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{c.name}</span>
                  <span style={{ font: "600 11.5px 'JetBrains Mono',monospace", color: 'var(--txt)' }}>{c.percentage.toFixed(1)}%</span>
                </div>
              ))}
              {categoryData.length === 0 && <div style={{ fontSize: 13, color: 'var(--sub)' }}>No categories yet.</div>}
            </div>
          </Card>
        </div>
      </div>

      {showExport && <ExportModal onClose={() => setShowExport(false)} />}
    </ScreenWrap>
  );
}

function StatCard({ label, value, sub, valueSmall, valueColor }) {
  return (
    <div style={{ ...cardBase, padding: '16px 18px', minWidth: 0 }}>
      <div style={monoLabel}>{label}</div>
      <div style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: valueSmall ? 'clamp(15px,1.4vw,19px)' : 'clamp(18px,1.7vw,24px)', letterSpacing: '-.02em', color: valueColor || 'var(--hd)', marginTop: valueSmall ? 10 : 8, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{value}</div>
      <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 6 }}>{sub}</div>
    </div>
  );
}
