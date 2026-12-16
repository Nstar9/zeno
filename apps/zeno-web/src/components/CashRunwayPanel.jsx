import { useNavigate } from 'react-router-dom';
import { usePreferences } from '../contexts/PreferencesContext';
import { formatCurrency as formatCurrencyUtil } from '../utils/formatters';
import { Card, CardTitle, LinkBtn } from './console/ui';
import { monoLabel } from './console/styles';

export default function CashRunwayPanel({ runway, compact = false }) {
  const navigate = useNavigate();
  const { preferences } = usePreferences();
  const fmt = (a) => formatCurrencyUtil(a, preferences.currency);

  if (!runway) return null;

  const goalPct = runway.goals?.overall_progress_percent || 0;
  const hasGoals = (runway.goals?.count || 0) > 0;

  if (compact) {
    return (
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(140px,1fr))', gap: 10 }}>
        <MiniStat label="Monthly burn" value={fmt(runway.monthly_burn)} />
        <MiniStat label="Room to save" value={fmt(runway.discretionary_room)} accent />
        <MiniStat label="Tax reserve / qtr" value={fmt(runway.quarterly_tax_reserve)} />
        {hasGoals && <MiniStat label="Goals saved" value={`${goalPct.toFixed(0)}%`} sub={`${runway.goals.active_count} active`} />}
      </div>
    );
  }

  return (
    <Card>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
        <CardTitle>Cash runway</CardTitle>
        <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
          <LinkBtn onClick={() => navigate('/goals')}>Goals →</LinkBtn>
          <LinkBtn onClick={() => navigate('/ask')}>Ask Zeno →</LinkBtn>
        </div>
      </div>
      <p style={{ fontSize: 12.5, color: 'var(--sub)', margin: '8px 0 0', lineHeight: 1.45 }}>
        Based on your last {runway.months_analyzed} months{runway.has_bank_data ? ' of bank activity' : ' of logged expenses'}.
        {!runway.has_bank_data && ' Connect a bank for richer projections.'}
      </p>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(150px,1fr))', gap: 12, marginTop: 16 }}>
        <StatBlock label="Monthly burn" value={fmt(runway.monthly_burn)} hint={`Business receipts avg ${fmt(runway.monthly_business_spend)}/mo`} />
        <StatBlock label="Discretionary room" value={fmt(runway.discretionary_room)} accent hint="Estimated monthly surplus for goals" />
        <StatBlock label="Quarterly tax reserve" value={fmt(runway.quarterly_tax_reserve)} hint={`≈ ${fmt(runway.estimated_annual_tax_savings)}/yr deductions`} />
        {runway.runway_months != null && (
          <StatBlock label="Spending runway" value={`${runway.runway_months} mo`} hint="Surplus ÷ burn (planning estimate)" />
        )}
      </div>

      {hasGoals ? (
        <div style={{ marginTop: 18, padding: '14px 16px', borderRadius: 12, background: 'var(--chip)', border: '1px solid var(--chipbd)' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10 }}>
            <div>
              <div style={{ fontWeight: 700, fontSize: 13, color: 'var(--txt)' }}>Savings goals</div>
              <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 3 }}>
                {fmt(runway.goals.total_saved)} of {fmt(runway.goals.total_target)} · {runway.goals.active_count} active
              </div>
            </div>
            <span style={{ font: "700 15px 'JetBrains Mono',monospace", color: 'var(--accTxt)' }}>{goalPct.toFixed(0)}%</span>
          </div>
          <div style={{ height: 6, borderRadius: 4, background: 'var(--line)', marginTop: 10, overflow: 'hidden' }}>
            <div style={{ height: '100%', width: `${Math.min(goalPct, 100)}%`, background: 'var(--acc)', borderRadius: 4 }} />
          </div>
          {runway.goals.items?.length > 0 && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginTop: 12 }}>
              {runway.goals.items.slice(0, 3).map((g) => (
                <div key={g.id} style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, color: 'var(--b2)' }}>
                  <span>{g.name}</span>
                  <span style={{ font: "600 11px 'JetBrains Mono',monospace", color: 'var(--mut)' }}>{g.progress_percent}%</span>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : (
        <button type="button" onClick={() => navigate('/goals')} className="zc-hoverbd" style={{ marginTop: 16, width: '100%', textAlign: 'left', padding: '12px 14px', borderRadius: 11, border: '1px dashed var(--chipbd)', background: 'transparent', cursor: 'pointer', fontFamily: 'inherit' }}>
          <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--txt)' }}>Set a savings goal</div>
          <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 3 }}>Vacation, tax reserve, emergency fund — with projected completion dates.</div>
        </button>
      )}
    </Card>
  );
}

function StatBlock({ label, value, hint, accent }) {
  return (
    <div style={{ padding: '12px 14px', borderRadius: 11, background: 'var(--chip)', border: '1px solid var(--chipbd)' }}>
      <div style={monoLabel}>{label}</div>
      <div style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: 20, color: accent ? 'var(--accTxt)' : 'var(--hd)', marginTop: 6 }}>{value}</div>
      {hint && <div style={{ fontSize: 11, color: 'var(--mut)', marginTop: 5, lineHeight: 1.35 }}>{hint}</div>}
    </div>
  );
}

function MiniStat({ label, value, sub, accent }) {
  return (
    <div style={{ padding: '10px 12px', borderRadius: 10, background: 'var(--chip)', border: '1px solid var(--chipbd)' }}>
      <div style={{ ...monoLabel, fontSize: 9 }}>{label}</div>
      <div style={{ fontWeight: 700, fontSize: 14, color: accent ? 'var(--accTxt)' : 'var(--hd)', marginTop: 4 }}>{value}</div>
      {sub && <div style={{ fontSize: 10, color: 'var(--mut)', marginTop: 2 }}>{sub}</div>}
    </div>
  );
}
