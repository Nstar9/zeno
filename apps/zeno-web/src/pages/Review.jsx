import { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';

import api from '../services/api';
import { usePreferences } from '../contexts/PreferencesContext';
import { formatCurrency as formatCurrencyUtil, formatLongDate } from '../utils/formatters';
import { PageHeader, Card, CardTitle, ScreenWrap } from '../components/console/ui';
import { cardBase, monoLabel } from '../components/console/styles';

/**
 * The reviewer's desk.
 *
 * Every action here is on the record, and the time between them is how
 * minutes-per-close gets measured -- so the screen is built for doing the
 * work, not for looking at it. A waiver needs a reason a later accountant can
 * read. Sign-off is refused by the server while anything blocking is open,
 * and that refusal is shown verbatim rather than paraphrased.
 */

const MIN_NOTE = 10;

const monthLabel = (isoDate) =>
  new Date(`${isoDate}T00:00:00`).toLocaleDateString(undefined, { month: 'long', year: 'numeric' });

const minutes = (seconds) => {
  if (!seconds) return '0 min';
  const m = Math.round(seconds / 60);
  return m < 1 ? '<1 min' : `${m} min`;
};

const button = (primary, disabled) => ({
  font: `${primary ? 700 : 600} 12.5px 'Hanken Grotesk',system-ui,sans-serif`,
  background: primary ? 'var(--acc)' : 'transparent',
  color: primary ? '#fff' : 'var(--sub)',
  border: primary ? 'none' : '1px solid var(--chipbd)',
  padding: '8px 13px', borderRadius: 8,
  cursor: disabled ? 'not-allowed' : 'pointer',
  opacity: disabled ? 0.5 : 1,
});

function WaiveBox({ onWaive, busy, suggested }) {
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState('');
  const short = note.trim().length < MIN_NOTE;

  if (!open) {
    return (
      <div style={{ display: 'flex', gap: 8, marginTop: 9, flexWrap: 'wrap' }}>
        {suggested && (
          // Prefilled, never submitted for them: the reviewer reads it, can
          // edit it, and still has to press accept.
          <button type="button" onClick={() => { setNote(suggested); setOpen(true); }} style={{ ...button(true, false), padding: '5px 11px', fontSize: 12 }}>
            Accept with the customer&apos;s reason
          </button>
        )}
        <button type="button" onClick={() => setOpen(true)} style={{ ...button(false, false), padding: '5px 11px', fontSize: 12 }}>Accept as is</button>
      </div>
    );
  }
  return (
    <div style={{ marginTop: 10 }}>
      <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} autoFocus
        placeholder="Why is this acceptable? An accountant may read this later."
        style={{ width: '100%', boxSizing: 'border-box', background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 8, padding: '8px 10px', color: 'var(--txt)', fontFamily: 'inherit', fontSize: 13, resize: 'vertical' }} />
      <div style={{ display: 'flex', gap: 8, marginTop: 7, alignItems: 'center' }}>
        <button type="button" disabled={short || busy} onClick={() => onWaive(note.trim())} style={button(true, short || busy)}>Accept with this reason</button>
        <button type="button" onClick={() => { setOpen(false); setNote(''); }} style={button(false, false)}>Cancel</button>
        {short && <span style={{ fontSize: 11.5, color: 'var(--mut)' }}>A short sentence at least.</span>}
      </div>
    </div>
  );
}

function CustomerSaid({ entry, sends }) {
  const r = entry.response;
  let text = null;
  if (!r) {
    if (entry.item_status === 'open') {
      text = sends ? `Asked the customer${sends > 1 ? ` ${sends} times` : ''}. No reply yet.` : "On the customer's list. Not sent yet.";
    }
  } else if (r.action === 'explain') text = `Customer: “${r.note}”`;
  else if (r.receipt_added) text = 'Customer sent a receipt.';
  else if (r.action === 'category') text = `Customer filed it as ${r.value}.`;
  else if (r.action === 'flow') text = `Customer said this money is: ${r.value}.`;
  else if (r.action === 'confirm') text = 'Customer confirmed the details.';
  else if (r.action === 'fields') text = 'Customer corrected the details.';
  if (!text) return null;
  return (
    <div style={{ fontSize: 12.5, color: 'var(--b2)', marginTop: 7, padding: '7px 10px', background: 'var(--chip)', borderRadius: 7, lineHeight: 1.5, overflowWrap: 'anywhere' }}>
      {text}
    </div>
  );
}

function AgentBrief({ agent, busy, onRun }) {
  if (!agent) return null;
  const req = agent.request;
  const lastRun = agent.runs?.[0];
  const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
  const day = (iso) => formatLongDate(iso.slice(0, 10));

  return (
    <Card style={{ marginTop: 12, padding: '14px 20px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
        <CardTitle>Zeno&apos;s work on this month</CardTitle>
        <button type="button" disabled={busy} onClick={onRun} style={button(false, busy)}>Run the agent now</button>
      </div>
      <ul style={{ margin: '10px 0 0', paddingLeft: 18, fontSize: 13, color: 'var(--sub)', lineHeight: 1.75 }}>
        {agent.handover_reason && <li style={{ color: 'var(--txt)' }}>Handed to you: {agent.handover_reason}</li>}
        {agent.fit?.reasons?.map((r) => <li key={r.code} style={{ color: 'var(--warn)' }}>Not a Zeno Books fit: {r.message}</li>)}
        {agent.fit?.flags?.map((f) => <li key={f.code} style={{ color: 'var(--warn)' }}>Worth raising with the customer: {f.message}</li>)}
        {agent.filed?.length > 0 && (
          <li>Filed {plural(agent.filed.length, 'receipt')} the way the customer always files that vendor.</li>
        )}
        {req ? (
          <li>
            {req.sends === 0
              ? 'Nothing has been sent to the customer yet.'
              : `Asked the customer ${req.sends === 1 ? 'once' : `${req.sends} times`}${req.last_sent_at ? `, last on ${day(req.last_sent_at)}` : ''}${req.last_channels?.length ? ` by ${req.last_channels.join(' and ')}` : ''}.`}
            {' '}{req.counts.open} waiting, {req.counts.answered} answered, {req.counts.settled} sorted.
          </li>
        ) : (
          <li>Nothing needed asking.</li>
        )}
        {req?.next_send_at && <li>Next reminder {day(req.next_send_at)}.</li>}
        {req?.reminders_stopped && <li>The customer turned reminders off.</li>}
        {req?.last_send_error && <li style={{ color: '#F2616B' }}>{req.last_send_error}</li>}
        {agent.channels_configured?.length === 0 && !req?.last_send_error && (
          <li style={{ color: 'var(--warn)' }}>No message channel is set up, so Zeno cannot reach customers.</li>
        )}
        {lastRun?.status === 'failed' && <li style={{ color: '#F2616B' }}>Last run failed: {lastRun.error}</li>}
      </ul>
    </Card>
  );
}

export default function Review() {
  const { preferences } = usePreferences();
  const fmt = (a) => formatCurrencyUtil(a, preferences.currency);

  const [queue, setQueue] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [forbidden, setForbidden] = useState(false);
  const [busy, setBusy] = useState(false);
  const [reason, setReason] = useState('');

  const fail = (err, fallback) => {
    if (err.response?.status === 403) { setForbidden(true); return; }
    toast.error(err.response?.data?.message || fallback);
  };

  const loadQueue = useCallback(async () => {
    try {
      const { data } = await api.get('/close/review-queue');
      setQueue(data.queue || []);
    } catch (err) {
      fail(err, 'Could not load the queue.');
    } finally {
      setLoading(false);
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const loadPeriod = useCallback(async (id) => {
    try {
      const { data } = await api.get(`/close/periods/${id}`);
      setSelected(data);
      setReason('');
    } catch (err) {
      fail(err, 'Could not load that month.');
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { loadQueue(); }, [loadQueue]);

  const run = async (request, fallback, success) => {
    setBusy(true);
    try {
      await request();
      if (success) toast.success(success);
      await Promise.all([loadQueue(), selected && loadPeriod(selected.id)]);
    } catch (err) {
      fail(err, fallback);
    } finally {
      setBusy(false);
    }
  };

  if (forbidden) {
    return (
      <ScreenWrap>
        <PageHeader title="Review" subtitle="Reviewer only." />
        <Card style={{ padding: 24, fontSize: 13.5, color: 'var(--sub)' }}>This desk is for Zeno reviewers.</Card>
      </ScreenWrap>
    );
  }

  const open = (selected?.exceptions || []).filter((e) => e.status === 'open');
  const blocking = open.filter((e) => e.severity === 'blocking');
  const canSignOff = selected && selected.status !== 'closed' && selected.ready_to_close;

  return (
    <ScreenWrap>
      <PageHeader title="Review" subtitle="Months sent for sign-off, oldest first." right={<span style={monoLabel}>{queue.length} waiting</span>} />

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(220px, 280px) 1fr', gap: 14, alignItems: 'start' }} className="zc-close-grid">
        <div style={{ ...cardBase, overflow: 'hidden' }}>
          {loading ? (
            <div style={{ padding: 16, fontSize: 13, color: 'var(--sub)' }}>Loading…</div>
          ) : queue.length === 0 ? (
            <div style={{ padding: 16, fontSize: 13, color: 'var(--sub)', lineHeight: 1.6 }}>Nothing waiting. Every submitted month has been handled.</div>
          ) : queue.map((p) => (
            <button key={p.id} type="button" onClick={() => loadPeriod(p.id)}
              style={{ display: 'block', width: '100%', textAlign: 'left', padding: '12px 14px', border: 'none', borderBottom: '1px solid var(--line2)', cursor: 'pointer', background: selected?.id === p.id ? 'var(--accSoft)' : 'transparent', fontFamily: 'inherit' }}>
              <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--txt)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{p.customer_email}</div>
              <div style={{ fontSize: 11.5, color: 'var(--sub)', marginTop: 3 }}>
                {monthLabel(p.period_start)} · {p.blocking_open ? `${p.blocking_open} blocking` : 'ready'}
              </div>
            </button>
          ))}
        </div>

        {!selected ? (
          <Card style={{ padding: 22, fontSize: 13.5, color: 'var(--sub)' }}>Pick a month from the queue.</Card>
        ) : (
          <div>
            <div style={{ ...cardBase, padding: '18px 20px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap', alignItems: 'baseline' }}>
                <span style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: 21, color: 'var(--hd)' }}>{monthLabel(selected.period_start)}</span>
                <span style={monoLabel}>{selected.status.replace('_', ' ')} · {minutes(selected.reviewer_seconds)} of review</span>
              </div>

              <div style={{ display: 'flex', gap: 26, marginTop: 14, flexWrap: 'wrap' }}>
                {[['Income', selected.totals?.income], ['Expenses', selected.totals?.expenses], ['Potential deductions', selected.totals?.potential_deductions]].map(([label, v]) => (
                  <div key={label}>
                    <div style={{ ...monoLabel, fontSize: 9 }}>{label}</div>
                    <div style={{ font: "600 15px 'JetBrains Mono',monospace", color: 'var(--txt)', marginTop: 5 }}>{fmt(v ?? 0)}</div>
                  </div>
                ))}
                {['blocking_open', 'warnings_open', 'resolved', 'waived'].map((k) => (
                  <div key={k}>
                    <div style={{ ...monoLabel, fontSize: 9 }}>{k.replace('_open', '').replace('_', ' ')}</div>
                    <div style={{ font: "600 15px 'JetBrains Mono',monospace", color: k === 'blocking_open' && selected[k] ? '#F2616B' : 'var(--txt)', marginTop: 5 }}>{selected[k]}</div>
                  </div>
                ))}
              </div>

              {selected.status === 'closed' ? (
                <div style={{ marginTop: 16 }}>
                  {selected.late_changes > 0 && (
                    <p style={{ fontSize: 13, color: 'var(--txt)', margin: '0 0 10px' }}>
                      {selected.late_changes} change{selected.late_changes === 1 ? '' : 's'} recorded after sign-off.
                    </p>
                  )}
                  <textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={2}
                    placeholder="Reason for reopening — this goes on the record."
                    style={{ width: '100%', boxSizing: 'border-box', background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 8, padding: '8px 10px', color: 'var(--txt)', fontFamily: 'inherit', fontSize: 13 }} />
                  <button type="button" disabled={busy || reason.trim().length < MIN_NOTE}
                    onClick={() => run(() => api.post(`/close/periods/${selected.id}/reopen`, { reason: reason.trim() }), 'Could not reopen.', 'Month reopened.')}
                    style={{ ...button(false, busy || reason.trim().length < MIN_NOTE), marginTop: 8 }}>
                    Reopen month
                  </button>
                </div>
              ) : (
                <div style={{ display: 'flex', gap: 10, marginTop: 16, alignItems: 'center', flexWrap: 'wrap' }}>
                  <button type="button" disabled={busy} onClick={() => run(() => api.post(`/close/periods/${selected.id}/refresh`), 'Could not refresh.')} style={button(false, busy)}>Re-check data</button>
                  <button type="button" disabled={busy || !canSignOff}
                    onClick={() => run(() => api.post(`/close/periods/${selected.id}/sign-off`), 'Could not sign off.', 'Month closed.')}
                    style={button(true, busy || !canSignOff)}>
                    Sign off and close
                  </button>
                  <span style={{ fontSize: 12, color: 'var(--mut)' }}>
                    {blocking.length ? `${blocking.length} blocking — fix the data or accept each with a reason.`
                      : !selected.ready_to_close ? 'Nothing blocking, but the month has not ended yet.'
                        : 'Ready to close.'}
                  </span>
                </div>
              )}
            </div>

            {selected.status !== 'closed' && (
              <AgentBrief agent={selected.agent} busy={busy}
                onRun={() => run(() => api.post(`/close/periods/${selected.id}/run-agent`), 'Could not run the agent.', 'Agent ran.')} />
            )}

            {open.length > 0 && selected.status !== 'closed' && (
              <Card style={{ marginTop: 12, padding: 0 }}>
                <div style={{ padding: '14px 20px', borderBottom: '1px solid var(--line2)' }}>
                  <CardTitle>Open items</CardTitle>
                </div>
                {open.map((e) => {
                  const d = e.detail || {};
                  return (
                    <div key={e.id} style={{ padding: '13px 20px', borderBottom: '1px solid var(--line2)' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 14, flexWrap: 'wrap', alignItems: 'baseline' }}>
                        <span style={{ fontWeight: 600, fontSize: 13.5, color: 'var(--txt)' }}>
                          {d.vendor || 'Untitled'}
                          <span style={{ marginLeft: 8, font: "600 10px 'JetBrains Mono',monospace", textTransform: 'uppercase', letterSpacing: '.06em', color: e.severity === 'blocking' ? '#F2616B' : 'var(--sub)' }}>{e.severity}</span>
                        </span>
                        <span style={{ font: "600 13px 'JetBrains Mono',monospace", color: 'var(--txt)' }}>{d.amount != null ? fmt(d.amount) : '—'}</span>
                      </div>
                      <div style={{ fontSize: 12.5, color: 'var(--sub)', marginTop: 4, lineHeight: 1.5 }}>
                        {d.date ? `${formatLongDate(d.date)} · ` : ''}{e.message}{d.reason ? ` (${d.reason})` : ''}
                      </div>
                      {selected.agent?.by_exception?.[e.id] && (
                        <CustomerSaid entry={selected.agent.by_exception[e.id]} sends={selected.agent.request?.sends} />
                      )}
                      <WaiveBox busy={busy} suggested={selected.agent?.by_exception?.[e.id]?.suggested_note}
                        onWaive={(note) => run(() => api.post(`/close/exceptions/${e.id}/waive`, { note }), 'Could not accept that item.')} />
                    </div>
                  );
                })}
              </Card>
            )}
          </div>
        )}
      </div>
    </ScreenWrap>
  );
}
