import { useCallback, useEffect, useState } from 'react';

import api from '../services/api';
import { Card, CardTitle } from './console/ui';
import { monoLabel } from './console/styles';

/**
 * What UPI costs an Indian merchant.
 *
 * The exemption is a cliff — under ₹1 lakh received in a month nothing is
 * charged, a rupee over and every qualifying payment is — so the number
 * that matters most is how much room is left, shown while the month is
 * still running and something can be done about it.
 */

const inr = (value) => {
  try {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency', currency: 'INR', maximumFractionDigits: 0,
    }).format(value ?? 0);
  } catch {
    return `₹${Math.round(value ?? 0).toLocaleString('en-IN')}`;
  }
};

const VERDICT_TONE = {
  charged_more: '#B03A2E',
  charged_less: 'var(--sub)',
  agrees: 'var(--accTxt)',
  not_charged_yet: 'var(--sub)',
  in_progress: 'var(--sub)',
};

function Meter({ received, exemption }) {
  if (!exemption) return null;
  const pct = Math.min(100, Math.round((received / exemption) * 100));
  const over = received >= exemption;
  return (
    <div style={{ marginTop: 12 }}>
      <div style={{ height: 7, borderRadius: 999, background: 'var(--line2)', overflow: 'hidden' }}>
        <div style={{
          width: `${pct}%`, height: '100%', borderRadius: 999,
          background: over ? '#B03A2E' : pct >= 85 ? 'var(--warn)' : 'var(--acc)',
          transition: 'width .5s ease',
        }} />
      </div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 6, fontSize: 11.5, color: 'var(--sub)' }}>
        <span>{inr(received)} received</span>
        <span>{over ? 'over the free limit' : `${inr(exemption)} stays free`}</span>
      </div>
    </div>
  );
}

export default function UpiCard() {
  const [upi, setUpi] = useState(null);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get('/stats/upi');
      setUpi(data?.applies === false && !data.this_month ? null : data);
    } catch {
      setUpi(null);
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  if (!upi || !upi.this_month) return null;
  const month = upi.this_month;
  const last = upi.last_month;
  const rule = upi.rule;

  return (
    <Card style={{ marginTop: 12, padding: '16px 20px' }}>
      <CardTitle>UPI charges</CardTitle>

      <p style={{ fontSize: 14, color: 'var(--txt)', margin: '8px 0 2px', fontWeight: 600, lineHeight: 1.5 }}>
        {upi.headline}
      </p>
      {upi.note && (
        <p style={{ fontSize: 12.5, color: 'var(--sub)', margin: '4px 0 0', lineHeight: 1.55 }}>{upi.note}</p>
      )}

      <Meter received={month.received} exemption={month.exemption} />

      <div style={{ display: 'flex', gap: 24, flexWrap: 'wrap', marginTop: 14 }}>
        {[
          ['This month', inr(month.estimated_fee), month.in_progress ? 'so far' : null],
          ['Last month', inr(last?.estimated_fee || 0), null],
          [`${upi.year?.year_label || 'This year'}`, inr(upi.year?.estimated_fee || 0), null],
          ['Payments over ₹2,000', `${month.would_be_chargeable_count}`, month.exempt ? 'free this month' : null],
        ].map(([label, value, hint]) => (
          <div key={label}>
            <div style={{ ...monoLabel, fontSize: 9 }}>{label}</div>
            <div style={{ font: "600 15px 'JetBrains Mono',monospace", color: 'var(--txt)', marginTop: 5 }}>{value}</div>
            {hint && <div style={{ fontSize: 11, color: 'var(--mut)', marginTop: 2 }}>{hint}</div>}
          </div>
        ))}
      </div>

      {/* What the rail actually took, against what the rule says it should have. */}
      {last && last.charges_seen_count > 0 && (
        <p style={{ fontSize: 12.5, color: VERDICT_TONE[last.verdict] || 'var(--sub)', margin: '14px 0 0', lineHeight: 1.55 }}>
          Last month your provider took {inr(last.charged_seen)}; the rule works out to {inr(last.estimated_fee)}.
        </p>
      )}

      {upi.splits?.length > 0 && (
        <div style={{ marginTop: 14, padding: '11px 13px', borderRadius: 10, background: 'var(--chip)', border: '1px solid var(--chipbd)' }}>
          <div style={{ fontSize: 12.5, fontWeight: 600, color: 'var(--txt)' }}>
            {upi.splits.length} payer{upi.splits.length === 1 ? '' : 's'} paid in parts that each sit under ₹2,000
          </div>
          <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 4, lineHeight: 1.55 }}>
            {upi.splits.slice(0, 3).map((s) => `${s.payer} · ${s.payments} payments · ${inr(s.total)}`).join(' · ')}
            {'. '}Worth knowing that the department reads the same UPI data, so a split that looks deliberate is visible there too.
          </div>
        </div>
      )}

      <p style={{ fontSize: 11.5, color: 'var(--mut)', margin: '14px 0 0', lineHeight: 1.5 }}>
        {rule?.rate_percent}% on payments above {inr(rule?.applies_above)}, capped at {inr(rule?.fee_cap)} from {inr(rule?.cap_reached_at)}.
        Money from friends and family is never charged.
        {rule?.confirmed === false && ' This rule has not been confirmed against the circular yet.'}
      </p>
    </Card>
  );
}
