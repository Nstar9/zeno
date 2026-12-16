import { useCallback, useEffect, useMemo, useState } from 'react';
import toast from 'react-hot-toast';

import api from '../services/api';
import { usePreferences } from '../contexts/PreferencesContext';
import { formatCurrency as formatCurrencyUtil, formatLongDate } from '../utils/formatters';
import { PageHeader, Card, CardTitle, ScreenWrap } from '../components/console/ui';
import { cardBase, monoLabel } from '../components/console/styles';
import AccountantSharesCard from '../components/AccountantSharesCard';
import TdsCard from '../components/TdsCard';
import UpiCard from '../components/UpiCard';

/**
 * What each kind of money movement means, in the customer's language.
 *
 * The order here is the order of the buttons, and it puts "business income"
 * first because that is the common answer. The descriptions exist because
 * "transfer" and "refund" both sound like they might be income to someone who
 * has never filed a Schedule C.
 */
const FLOW_CHOICES = [
  { id: 'income', label: 'Business income', hint: 'A client or platform paid you' },
  { id: 'transfer', label: 'My own money', hint: 'Moved between your accounts' },
  { id: 'refund', label: 'A refund', hint: 'Money back on something you bought' },
  { id: 'payroll', label: 'Salary', hint: 'Wages from an employer — taxed already' },
  { id: 'other', label: 'Something else', hint: 'Interest, a loan, a gift' },
];

const EXCLUDED_LABELS = {
  transfer: 'Your own transfers',
  refund: 'Refunds',
  payroll: 'Salary',
  other: 'Interest, loans and other',
};

export default function Tax() {
  const { preferences } = usePreferences();
  const [estimate, setEstimate] = useState(null);
  const [gstMonth, setGstMonth] = useState(null);
  // Tax is shown in the currency of the customer's jurisdiction, whatever
  // they chose to browse expenses in: a rupee estimate in dollars is wrong.
  const fmt = (a) => formatCurrencyUtil(a, estimate?.currency || preferences.currency);

  const [review, setReview] = useState([]);
  const [loading, setLoading] = useState(true);
  const [locked, setLocked] = useState(false);
  const [saving, setSaving] = useState(null);

  // No year is sent: the API answers for the current tax year where the
  // business is -- the calendar year in the US, April to March in India.
  const load = useCallback(async () => {
    const now = new Date();
    api.get('/invoices/gst', { params: { year: now.getFullYear(), month: now.getMonth() + 1 } })
      .then((r) => setGstMonth(r.data)).catch(() => setGstMonth(null));
    setLoading(true);
    try {
      const [estimateRes, incomeRes] = await Promise.all([
        api.get('/stats/tax-estimate'),
        api.get('/stats/income'),
      ]);
      setEstimate(estimateRes.data);
      setReview(incomeRes.data.needs_review || []);
      setLocked(false);
    } catch (err) {
      if (err.response?.status === 403) {
        setLocked(true);
      } else {
        toast.error(err.response?.data?.message || 'Could not load your tax estimate.');
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const classify = async (transactionId, flowType) => {
    setSaving(transactionId);
    // Remove it from the queue straight away. The customer has answered; making
    // them watch a spinner to see their own decision land is pointless.
    setReview((rows) => rows.filter((r) => r.id !== transactionId));
    try {
      await api.patch(`/bank/transactions/${transactionId}/flow`, { flow_type: flowType });
      const { data } = await api.get('/stats/tax-estimate');
      setEstimate(data);
    } catch (err) {
      toast.error(err.response?.data?.message || 'Could not save that. Please try again.');
      load();
    } finally {
      setSaving(null);
    }
  };

  const due = estimate?.next_payment_due;
  const urgent = due && due.days_away <= 21;

  const excluded = useMemo(
    () => Object.entries(estimate?.income_excluded || {}).filter(([, v]) => v.amount > 0),
    [estimate],
  );

  if (locked) {
    return (
      <ScreenWrap>
        <PageHeader title="Tax" subtitle="Know what to set aside, before it is due." />
        <Card style={{ padding: 28, textAlign: 'center' }}>
          <p style={{ fontSize: 15, color: 'var(--txt)', margin: 0, fontWeight: 600 }}>
            Estimated tax set-aside is part of Zeno Tax.
          </p>
          <p style={{ fontSize: 13.5, color: 'var(--sub)', margin: '8px 0 18px', lineHeight: 1.6 }}>
            Connect your bank and Zeno works out what you earned, what you can
            deduct, and roughly what to put aside for each quarter.
          </p>
          <a
            href="/pricing"
            style={{ display: 'inline-block', background: 'var(--acc)', color: '#fff', textDecoration: 'none', fontWeight: 700, fontSize: 14, padding: '11px 20px', borderRadius: 10 }}
          >
            See Zeno Tax
          </a>
        </Card>
      </ScreenWrap>
    );
  }

  return (
    <ScreenWrap>
      <PageHeader
        title="Tax"
        subtitle={`Estimated set-aside for ${estimate?.year_label || 'this year'}${estimate?.form ? ` (${estimate.form})` : ''}. Not a filing, and not tax advice.`}
        right={due ? <span style={monoLabel}>{due.label} due {formatLongDate(due.due_date)}</span> : null}
      />

      {loading && !estimate ? (
        <Card style={{ padding: 20, fontSize: 13, color: 'var(--sub)' }}>Working it out…</Card>
      ) : (
        <>
          {/* The headline number, with its working underneath. A figure that
              asks someone to move money has to show where it came from. */}
          <div style={{ ...cardBase, padding: '22px 24px' }}>
            <div style={monoLabel}>Estimated set-aside</div>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: 12, marginTop: 10, flexWrap: 'wrap' }}>
              <span style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: 42, letterSpacing: '-.02em', color: 'var(--accTxt)' }}>
                {fmt(estimate?.estimated_set_aside)}
              </span>
              <span style={{ fontSize: 13, color: 'var(--sub)' }}>
                {estimate?.working?.note
                  ? estimate.working.note
                  : estimate?.rate_is_effective
                    ? `an effective ${Math.round((estimate?.set_aside_rate || 0) * 1000) / 10}% of taxable profit`
                    : `at ${Math.round((estimate?.set_aside_rate || 0) * 100)}% of net profit`}
              </span>
            </div>

            <div style={{ display: 'flex', gap: 26, marginTop: 20, flexWrap: 'wrap' }}>
              {[
                ['Income', estimate?.business_income],
                ['Potential deductions', estimate?.potential_deductions, true],
                [estimate?.scheme?.deemed_profit ? 'Deemed profit' : 'Net profit', estimate?.estimated_net_profit],
                ...(estimate?.scheme?.deemed_profit ? [['Actual profit', estimate?.actual_net_profit]] : []),
              ].map(([label, value, negative]) => (
                <div key={label}>
                  <div style={{ ...monoLabel, fontSize: 9 }}>{label}</div>
                  <div style={{ font: "600 15px 'JetBrains Mono',monospace", color: 'var(--txt)', marginTop: 5 }}>
                    {negative ? '− ' : ''}{fmt(Math.abs(value ?? 0))}
                  </div>
                </div>
              ))}
            </div>

            {estimate?.tds_credit > 0 && (
              <p style={{ fontSize: 13, color: 'var(--txt)', margin: '16px 0 0', lineHeight: 1.6 }}>
                Estimated tax {fmt(estimate.estimated_tax)}, less {fmt(estimate.tds_credit)} your clients already deducted as TDS
                {estimate.estimated_tax < estimate.tds_credit ? ' — more was withheld than is owed; the refund is a filing matter.' : '.'}
                {estimate.tds_expected > 0 ? ` ${fmt(estimate.tds_expected)} of that is expected from invoices paid net of tax; Form 26AS will confirm it.` : ''}
                {' '}Receipts are grossed up to {fmt(estimate.gross_receipts)} before the scheme is applied.
              </p>
            )}
            <p style={{ fontSize: 11.5, color: 'var(--mut)', margin: '18px 0 0', lineHeight: 1.6, maxWidth: 620 }}>
              {estimate?.disclaimer}
            </p>
          </div>

          {estimate?.scheme?.reason && (
            <Card style={{ marginTop: 12, padding: '14px 18px' }}>
              <CardTitle>{estimate.scheme.section ? `Section ${estimate.scheme.section}` : 'How this is worked out'}</CardTitle>
              <p style={{ fontSize: 13, color: 'var(--sub)', margin: '6px 0 0', lineHeight: 1.6 }}>{estimate.scheme.reason}</p>
            </Card>
          )}

          {due && (
            <div style={{ ...cardBase, padding: '14px 18px', marginTop: 12, display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap', borderColor: urgent ? 'rgba(242,97,107,.35)' : 'var(--cardbd)' }}>
              <span style={{ width: 7, height: 7, borderRadius: '50%', background: urgent ? '#F2616B' : 'var(--accTxt)' }} />
              <span style={{ fontSize: 13.5, color: 'var(--txt)', fontWeight: 600 }}>
                {due.label} {due.payment_name} — {formatLongDate(due.due_date)}
              </span>
              <span style={{ fontSize: 13, color: urgent ? '#F2616B' : 'var(--sub)' }}>
                {due.days_away === 0 ? 'due today' : `${due.days_away} days away`} · covers {due.covers}
                {due.cumulative_share && due.cumulative_share < 1
                  ? ` · ${Math.round(due.cumulative_share * 100)}% of the year's estimate (${fmt((estimate?.estimated_set_aside || 0) * due.cumulative_share)}) due by then`
                  : ''}
              </span>
            </div>
          )}

          {estimate?.jurisdiction === 'IN' && (
            <TdsCard year={estimate.year} yearLabel={estimate.year_label} currency={estimate.currency} onChange={load} />
          )}

          {estimate?.jurisdiction === 'IN' && <UpiCard />}

          {estimate?.gst && (
            <Card style={{ marginTop: 12, padding: '16px 20px' }}>
              <CardTitle>GST</CardTitle>
              <p style={{ fontSize: 12.5, color: 'var(--sub)', margin: '6px 0 14px', lineHeight: 1.55 }}>
                {estimate.gst.registered
                  ? `You are GST-registered. ${estimate.gst.return_name} is due on the ${estimate.gst.return_due_day}th of each month. ${estimate.gst.note}`
                  : `Not GST-registered, as far as Zeno knows. Registration is required once services cross ${fmt(estimate.gst.registration_threshold_services)} a year (goods: ${fmt(estimate.gst.registration_threshold_goods)}). Add your GSTIN in Settings if you have one.`}
              </p>
              {gstMonth && (
                <p style={{ fontSize: 12.5, color: 'var(--txt)', margin: '0 0 12px', lineHeight: 1.55 }}>
                  <b>{new Date(gstMonth.year, gstMonth.month - 1, 1).toLocaleDateString(undefined, { month: 'long', year: 'numeric' })}</b> so far:
                  {' '}sales {fmt(gstMonth.sales.taxable_value)} with {fmt(gstMonth.sales.output_tax)} GST on {gstMonth.sales.invoices} invoice{gstMonth.sales.invoices === 1 ? '' : 's'};
                  {' '}input credit {fmt(gstMonth.purchases.input_credit)}; {gstMonth.net_payable > 0 ? `${fmt(gstMonth.net_payable)} to pay` : `${fmt(gstMonth.credit_carried)} credit carried forward`} on the {estimate.gst.return_due_day}th of next month.
                </p>
              )}
              <div style={{ display: 'flex', gap: 24, flexWrap: 'wrap' }}>
                {[['GST on your sales', fmt(estimate.gst.output_tax || 0)],
                  ['Input credit available', fmt(estimate.gst.input_credit)],
                  ['Net payable', fmt(estimate.gst.net_payable || 0)],
                  ['Purchase invoices with a GSTIN', `${estimate.gst.invoices_with_gstin} of ${estimate.gst.invoices_with_tax}`]].map(([label, value]) => (
                  <div key={label}>
                    <div style={{ ...monoLabel, fontSize: 9 }}>{label}</div>
                    <div style={{ font: "600 14px 'JetBrains Mono',monospace", color: 'var(--txt)', marginTop: 5 }}>{value}</div>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {/* The correction loop. Everything above only gets more accurate by
              someone answering these. */}
          {review.length > 0 && (
            <Card style={{ marginTop: 12, padding: 0 }}>
              <div style={{ padding: '16px 20px', borderBottom: '1px solid var(--line2)' }}>
                <CardTitle>{review.length} deposit{review.length === 1 ? '' : 's'} Zeno is unsure about</CardTitle>
                <p style={{ fontSize: 12.5, color: 'var(--sub)', margin: '6px 0 0', lineHeight: 1.55 }}>
                  These are counted as income right now, which is worth{' '}
                  <strong style={{ color: 'var(--txt)' }}>
                    {fmt((estimate?.income_needs_review_amount || 0) * (estimate?.set_aside_rate || 0))}
                  </strong>{' '}
                  of the set-aside above. Tell Zeno what they are and the number gets sharper.
                </p>
              </div>

              {review.map((row) => (
                <div key={row.id} style={{ padding: '14px 20px', borderBottom: '1px solid var(--line2)' }}>
                  <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 14, flexWrap: 'wrap' }}>
                    <span style={{ fontWeight: 600, fontSize: 13.5, color: 'var(--txt)' }}>{row.name || 'Deposit'}</span>
                    <span style={{ font: "600 13.5px 'JetBrains Mono',monospace", color: 'var(--txt)' }}>{fmt(row.amount)}</span>
                  </div>
                  <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 4 }}>
                    {row.date ? formatLongDate(row.date) : ''} · {row.reason}
                  </div>
                  <div style={{ display: 'flex', gap: 7, marginTop: 11, flexWrap: 'wrap' }}>
                    {FLOW_CHOICES.map((choice) => (
                      <button
                        key={choice.id}
                        type="button"
                        title={choice.hint}
                        disabled={saving === row.id}
                        onClick={() => classify(row.id, choice.id)}
                        style={{
                          font: "600 12px 'Hanken Grotesk',system-ui,sans-serif",
                          padding: '6px 11px',
                          borderRadius: 8,
                          cursor: 'pointer',
                          border: `1px solid ${choice.id === 'income' ? 'var(--accBd)' : 'var(--chipbd)'}`,
                          background: choice.id === 'income' ? 'var(--accSoft)' : 'var(--chip)',
                          color: choice.id === 'income' ? 'var(--accTxt)' : 'var(--sub)',
                          opacity: saving === row.id ? 0.5 : 1,
                        }}
                      >
                        {choice.label}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </Card>
          )}

          {excluded.length > 0 && (
            <Card style={{ marginTop: 12, padding: '16px 20px' }}>
              <CardTitle>Kept out of income</CardTitle>
              <p style={{ fontSize: 12.5, color: 'var(--sub)', margin: '6px 0 14px', lineHeight: 1.55 }}>
                Money that came in but is not business income, so it does not add
                to what you owe.
              </p>
              <div style={{ display: 'flex', gap: 24, flexWrap: 'wrap' }}>
                {excluded.map(([kind, value]) => (
                  <div key={kind}>
                    <div style={{ ...monoLabel, fontSize: 9 }}>{EXCLUDED_LABELS[kind] || kind}</div>
                    <div style={{ font: "600 14px 'JetBrains Mono',monospace", color: 'var(--txt)', marginTop: 5 }}>
                      {fmt(value.amount)}
                      <span style={{ fontSize: 11.5, color: 'var(--mut)', marginLeft: 7 }}>
                        {value.count} item{value.count === 1 ? '' : 's'}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          )}

          <AccountantSharesCard year={estimate?.year || new Date().getFullYear()} yearLabel={estimate?.year_label} />

          {estimate?.business_income === 0 && review.length === 0 && (
            <Card style={{ marginTop: 12, padding: 24, textAlign: 'center' }}>
              <p style={{ fontSize: 14, color: 'var(--txt)', margin: 0, fontWeight: 600 }}>
                No income found for {estimate?.year_label || 'this year'} yet.
              </p>
              <p style={{ fontSize: 13, color: 'var(--sub)', margin: '7px 0 0', lineHeight: 1.6 }}>
                Connect a bank account on the Banks page and Zeno will work out
                what you earned and what to set aside.
              </p>
            </Card>
          )}
        </>
      )}
    </ScreenWrap>
  );
}
