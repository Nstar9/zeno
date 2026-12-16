import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';

import api, { billingAPI } from '../services/api';
import BusinessProfileForm from '../components/BusinessProfileForm';
import { usePreferences } from '../contexts/PreferencesContext';
import { formatCurrency as formatCurrencyUtil, formatLongDate } from '../utils/formatters';
import { PageHeader, Card, CardTitle, ScreenWrap } from '../components/console/ui';
import { cardBase, monoLabel } from '../components/console/styles';
import RequestList from '../components/close/RequestList';

/**
 * The customer's view of their monthly close (Zeno Books).
 *
 * The customer does not sign off -- a reviewer does. What the customer can do
 * is see exactly what stands between their month and a clean close, fix the
 * underlying data, and send the month for review. Every item here was detected
 * from their data; none can be dismissed from this screen, because the only
 * honest ways an item goes away are fixing it or a reviewer accepting it.
 */

const STATUS = {
  open: { label: 'Open', tone: 'var(--sub)', bg: 'var(--chip)', bd: 'var(--chipbd)' },
  in_review: { label: 'With your reviewer', tone: 'var(--accTxt)', bg: 'var(--accSoft)', bd: 'var(--accBd)' },
  closed: { label: 'Closed', tone: '#1F9D6B', bg: 'rgba(31,157,107,.1)', bd: 'rgba(31,157,107,.3)' },
};

// Where each kind of problem gets fixed. Receipts on Expenses; bank charges
// on Banks; unconfirmed income on Tax, where the classification loop lives.
const FIX_ROUTE = {
  still_reading: '/expenses',
  unreadable: '/expenses',
  missing_amount: '/expenses',
  uncategorized: '/expenses',
  vague_category: '/expenses',
  low_confidence: '/expenses',
  missing_date: '/expenses',
  missing_receipt: '/banks',
  missing_receipt_small: '/banks',
  evidence_mismatch: '/banks',
  unconfirmed_income: '/tax',
  invoice_match: '/invoices',
  invoice_overdue: '/invoices',
};

const monthLabel = (isoDate) =>
  new Date(`${isoDate}T00:00:00`).toLocaleDateString(undefined, { month: 'long', year: 'numeric' });

function previousMonth() {
  const now = new Date();
  const d = new Date(now.getFullYear(), now.getMonth() - 1, 1);
  return { year: d.getFullYear(), month: d.getMonth() + 1 };
}

function agentLine(agent) {
  if (!agent) return 'Answer here, or from the link in your email.';
  const parts = [];
  if (agent.last_sent_at) parts.push(`Zeno last asked on ${formatLongDate(agent.last_sent_at.slice(0, 10))}.`);
  if (agent.reminders_stopped) parts.push('Reminders are off for this month.');
  else if (agent.next_send_at) parts.push(`Next reminder ${formatLongDate(agent.next_send_at.slice(0, 10))} if anything is still open.`);
  return parts.join(' ') || 'Answer here, or from the link in your email.';
}

function StatusPill({ status }) {
  const s = STATUS[status] || STATUS.open;
  return (
    <span style={{ font: "600 10.5px 'JetBrains Mono',monospace", letterSpacing: '.06em', textTransform: 'uppercase', color: s.tone, background: s.bg, border: `1px solid ${s.bd}`, padding: '4px 9px', borderRadius: 6 }}>
      {s.label}
    </span>
  );
}

function ExceptionRow({ item, fmt, onFix, muted }) {
  const d = item.detail || {};
  return (
    <div style={{ padding: '13px 20px', borderBottom: '1px solid var(--line2)', opacity: muted ? 0.6 : 1 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 14, alignItems: 'baseline', flexWrap: 'wrap' }}>
        <span style={{ fontWeight: 600, fontSize: 13.5, color: 'var(--txt)' }}>{d.vendor || 'Untitled'}</span>
        <span style={{ font: "600 13px 'JetBrains Mono',monospace", color: 'var(--txt)' }}>
          {d.amount != null ? fmt(d.amount) : '—'}
        </span>
      </div>
      <div style={{ fontSize: 12.5, color: 'var(--sub)', marginTop: 4, lineHeight: 1.5 }}>
        {d.date ? `${formatLongDate(d.date)} · ` : ''}{item.message}
      </div>
      {item.status === 'waived' && item.resolution_note && (
        <div style={{ fontSize: 12, color: 'var(--mut)', marginTop: 5 }}>Accepted by your reviewer: “{item.resolution_note}”</div>
      )}
      {item.status === 'open' && onFix && (
        <button type="button" onClick={() => onFix(item)}
          style={{ marginTop: 9, font: "600 12px 'Hanken Grotesk',system-ui,sans-serif", background: 'transparent', color: 'var(--accTxt)', border: '1px solid var(--accBd)', padding: '5px 11px', borderRadius: 7, cursor: 'pointer' }}>
          Fix this
        </button>
      )}
    </div>
  );
}

export default function Close() {
  const navigate = useNavigate();
  const { preferences } = usePreferences();
  const fmt = (a) => formatCurrencyUtil(a, preferences.currency);

  const [periods, setPeriods] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [locked, setLocked] = useState(false);
  const [showDone, setShowDone] = useState(false);
  // What Zeno is asking this customer for the selected month, if anything.
  const [ask, setAsk] = useState(null);

  const fail = (err, fallback) => {
    if (err.response?.status === 403) { setLocked(true); return; }
    toast.error(err.response?.data?.message || fallback);
  };

  const loadList = useCallback(async () => {
    try {
      const { data } = await api.get('/close/periods');
      setPeriods(data.periods || []);
      return data.periods || [];
    } catch (err) {
      fail(err, 'Could not load your months.');
      return [];
    } finally {
      setLoading(false);
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const loadPeriod = useCallback(async (id) => {
    try {
      const { data } = await api.get(`/close/periods/${id}`);
      setSelected(data);
      const res = await api.get(`/close/periods/${id}/request`).catch(() => null);
      setAsk(res?.data?.request || null);
    } catch (err) {
      fail(err, 'Could not load that month.');
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const answerItem = async (itemId, body) => {
    const { data } = await api.post(`/close/request-items/${itemId}/answer`, body);
    setAsk(data.request);
    await Promise.all([loadPeriod(selected.id), loadList()]);
  };

  const uploadItem = async (itemId, file) => {
    const form = new FormData();
    form.append('file', file);
    const { data } = await api.post(`/close/request-items/${itemId}/evidence`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    setAsk(data.request);
    await Promise.all([loadPeriod(selected.id), loadList()]);
  };

  useEffect(() => {
    loadList().then((list) => { if (list[0]) loadPeriod(list[0].id); });
  }, [loadList, loadPeriod]);

  const act = async (fn, fallback) => {
    setBusy(true);
    try {
      const { data } = await fn();
      setSelected(data);
      const res = await api.get(`/close/periods/${data.id}/request`).catch(() => null);
      setAsk(res?.data?.request || null);
      await loadList();
    } catch (err) {
      fail(err, fallback);
    } finally {
      setBusy(false);
    }
  };

  const openMonth = () => {
    const { year, month } = previousMonth();
    act(() => api.post('/close/periods', { year, month }), 'Could not open that month.');
  };

  const groups = useMemo(() => {
    const rows = selected?.exceptions || [];
    // Anything Zeno has already asked about is answered in the request card,
    // not listed a second time below it.
    const asked = new Set(
      selected?.status === 'closed' ? [] : (ask?.items || []).filter((i) => i.status !== 'settled').map((i) => i.exception_id),
    );
    return {
      blocking: rows.filter((e) => e.status === 'open' && e.severity === 'blocking' && !asked.has(e.id)),
      warnings: rows.filter((e) => e.status === 'open' && e.severity === 'warning' && !asked.has(e.id)),
      done: rows.filter((e) => e.status !== 'open'),
    };
  }, [selected, ask]);

  if (locked) {
    return (
      <ScreenWrap>
        <PageHeader title="Books" subtitle="Your month, closed properly." />
        <Card style={{ padding: 28 }}>
          <p style={{ fontSize: 15, color: 'var(--txt)', margin: 0, fontWeight: 600 }}>The monthly close is part of Zeno Books.</p>
          <p style={{ fontSize: 13.5, color: 'var(--sub)', margin: '8px 0 20px', lineHeight: 1.6 }}>
            A reviewer checks every month, chases what is missing, and signs off —
            so your books are ready for your accountant without you doing the bookkeeping.
          </p>
          <BusinessProfileForm onStartBooks={async () => {
            try {
              const res = await billingAPI.checkout('books', 'monthly');
              if (res.data?.url) window.location.href = res.data.url;
              else toast.error('Could not open checkout.');
            } catch (err) {
              toast.error(err.response?.data?.message || 'Checkout is not available yet.');
            }
          }} />
        </Card>
      </ScreenWrap>
    );
  }

  const prev = previousMonth();
  const prevOpened = periods.some((p) => {
    const d = new Date(`${p.period_start}T00:00:00`);
    return d.getFullYear() === prev.year && d.getMonth() + 1 === prev.month;
  });

  return (
    <ScreenWrap>
      <PageHeader
        title="Books"
        subtitle="Each month is checked, completed and signed off by your reviewer."
        right={!prevOpened && !loading ? (
          <button type="button" onClick={openMonth} disabled={busy}
            style={{ font: "700 13px 'Hanken Grotesk',system-ui,sans-serif", background: 'var(--acc)', color: '#fff', border: 'none', padding: '9px 15px', borderRadius: 9, cursor: 'pointer', opacity: busy ? 0.6 : 1 }}>
            Start {monthLabel(`${prev.year}-${String(prev.month).padStart(2, '0')}-01`)}
          </button>
        ) : null}
      />

      {loading ? (
        <Card style={{ padding: 20, fontSize: 13, color: 'var(--sub)' }}>Loading…</Card>
      ) : periods.length === 0 ? (
        <Card style={{ padding: 26, textAlign: 'center' }}>
          <p style={{ fontSize: 14.5, color: 'var(--txt)', margin: 0, fontWeight: 600 }}>No months started yet.</p>
          <p style={{ fontSize: 13, color: 'var(--sub)', margin: '7px 0 0', lineHeight: 1.6 }}>
            Start last month and Zeno will list everything that needs attention before it can close.
          </p>
        </Card>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(180px, 220px) 1fr', gap: 14, alignItems: 'start' }} className="zc-close-grid">
          <div style={{ ...cardBase, overflow: 'hidden' }}>
            {periods.map((p) => (
              <button key={p.id} type="button" onClick={() => loadPeriod(p.id)}
                style={{ display: 'block', width: '100%', textAlign: 'left', padding: '12px 14px', border: 'none', borderBottom: '1px solid var(--line2)', cursor: 'pointer', background: selected?.id === p.id ? 'var(--accSoft)' : 'transparent', fontFamily: 'inherit' }}>
                <div style={{ fontWeight: 600, fontSize: 13.5, color: 'var(--txt)' }}>{monthLabel(p.period_start)}</div>
                <div style={{ fontSize: 11.5, color: 'var(--sub)', marginTop: 3 }}>
                  {STATUS[p.status]?.label}{p.status !== 'closed' && p.blocking_open ? ` · ${p.blocking_open} to fix` : ''}
                </div>
              </button>
            ))}
          </div>

          {selected && (
            <div>
              <div style={{ ...cardBase, padding: '18px 20px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
                  <span style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: 22, color: 'var(--hd)' }}>{monthLabel(selected.period_start)}</span>
                  <StatusPill status={selected.status} />
                </div>

                <div style={{ display: 'flex', gap: 26, marginTop: 16, flexWrap: 'wrap' }}>
                  {[['Income', selected.totals?.income], ['Expenses', selected.totals?.expenses], ['Potential deductions', selected.totals?.potential_deductions]].map(([label, v]) => (
                    <div key={label}>
                      <div style={{ ...monoLabel, fontSize: 9 }}>{label}</div>
                      <div style={{ font: "600 15px 'JetBrains Mono',monospace", color: 'var(--txt)', marginTop: 5 }}>{fmt(v ?? 0)}</div>
                    </div>
                  ))}
                </div>

                {selected.status === 'closed' ? (
                  <p style={{ fontSize: 12.5, color: 'var(--sub)', margin: '14px 0 0', lineHeight: 1.6 }}>
                    Signed off {selected.closed_at ? formatLongDate(selected.closed_at.slice(0, 10)) : ''}. These are the
                    numbers your reviewer approved, and they will not change unless the month is reopened.
                    {selected.late_changes > 0 && (
                      <strong style={{ color: 'var(--txt)' }}> {selected.late_changes} change{selected.late_changes === 1 ? ' was' : 's were'} added after sign-off — your reviewer will see them.</strong>
                    )}
                  </p>
                ) : (
                  <div style={{ display: 'flex', gap: 10, marginTop: 16, flexWrap: 'wrap', alignItems: 'center' }}>
                    <button type="button" disabled={busy} onClick={() => act(() => api.post(`/close/periods/${selected.id}/refresh`), 'Could not check again.')}
                      style={{ font: "600 12.5px 'Hanken Grotesk',system-ui,sans-serif", background: 'transparent', color: 'var(--sub)', border: '1px solid var(--chipbd)', padding: '8px 13px', borderRadius: 8, cursor: 'pointer' }}>
                      Check again
                    </button>
                    {selected.status === 'open' && (
                      <button type="button" disabled={busy} onClick={() => act(() => api.post(`/close/periods/${selected.id}/submit`), 'Could not send for review.')}
                        style={{ font: "700 12.5px 'Hanken Grotesk',system-ui,sans-serif", background: 'var(--acc)', color: '#fff', border: 'none', padding: '8px 14px', borderRadius: 8, cursor: 'pointer', opacity: busy ? 0.6 : 1 }}>
                        Send to my reviewer
                      </button>
                    )}
                    <span style={{ fontSize: 12, color: 'var(--mut)' }}>
                      {selected.blocking_open
                        ? `${selected.blocking_open} item${selected.blocking_open === 1 ? '' : 's'} must be fixed before this month can close.`
                        : 'Nothing blocking. Your reviewer can sign this month off once it has ended.'}
                    </span>
                  </div>
                )}
              </div>

              {ask && selected.status !== 'closed' && ask.items.some((i) => i.status !== 'settled') && (
                <Card style={{ marginTop: 12, padding: 0 }}>
                  <div style={{ padding: '14px 20px', borderBottom: '1px solid var(--line2)' }}>
                    <CardTitle>
                      {ask.counts.open === 0
                        ? 'Everything Zeno asked is answered'
                        : ask.counts.open === 1 ? 'Zeno needs 1 answer from you' : `Zeno needs ${ask.counts.open} answers from you`}
                    </CardTitle>
                    <p style={{ fontSize: 12.5, color: 'var(--sub)', margin: '5px 0 0', lineHeight: 1.5 }}>{agentLine(selected.agent)}</p>
                  </div>
                  <RequestList items={ask.items} onAnswer={answerItem} onUpload={uploadItem} />
                </Card>
              )}

              {groups.blocking.length > 0 && (
                <Card style={{ marginTop: 12, padding: 0 }}>
                  <div style={{ padding: '14px 20px', borderBottom: '1px solid var(--line2)' }}>
                    <CardTitle>Needs fixing</CardTitle>
                  </div>
                  {groups.blocking.map((e) => <ExceptionRow key={e.id} item={e} fmt={fmt} onFix={(i) => navigate(FIX_ROUTE[i.kind] || '/expenses')} />)}
                </Card>
              )}

              {groups.warnings.length > 0 && (
                <Card style={{ marginTop: 12, padding: 0 }}>
                  <div style={{ padding: '14px 20px', borderBottom: '1px solid var(--line2)' }}>
                    <CardTitle>{selected.status === 'closed' ? 'Accepted at sign-off' : 'Worth a look'}</CardTitle>
                    <p style={{ fontSize: 12.5, color: 'var(--sub)', margin: '5px 0 0' }}>
                      {selected.status === 'closed'
                        ? 'Your reviewer saw these and closed the month with them. Ask them to reopen the month to change anything.'
                        : 'These do not stop the month closing.'}
                    </p>
                  </div>
                  {groups.warnings.map((e) => (
                    <ExceptionRow key={e.id} item={e} fmt={fmt}
                      onFix={selected.status === 'closed' ? null : (i) => navigate(FIX_ROUTE[i.kind] || '/expenses')} />
                  ))}
                </Card>
              )}

              {groups.done.length > 0 && (
                <Card style={{ marginTop: 12, padding: 0 }}>
                  <button type="button" onClick={() => setShowDone((v) => !v)}
                    style={{ display: 'block', width: '100%', textAlign: 'left', padding: '14px 20px', background: 'transparent', border: 'none', cursor: 'pointer', fontFamily: 'inherit', color: 'var(--sub)', fontSize: 13 }}>
                    {showDone ? 'Hide' : 'Show'} {groups.done.length} finished item{groups.done.length === 1 ? '' : 's'}
                  </button>
                  {showDone && groups.done.map((e) => <ExceptionRow key={e.id} item={e} fmt={fmt} muted />)}
                </Card>
              )}
            </div>
          )}
        </div>
      )}
    </ScreenWrap>
  );
}
