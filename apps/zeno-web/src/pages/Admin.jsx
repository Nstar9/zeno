import { Fragment, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';

import { adminAPI } from '../services/api';
import { getUser } from '../utils/auth';
import { PageHeader, ScreenWrap } from '../components/console/ui';
import { cardBase } from '../components/console/styles';

function Stat({ label, value, hint }) {
  return (
    <div style={{ ...cardBase, padding: '16px 18px' }}>
      <div style={{ font: "600 10px 'JetBrains Mono',monospace", letterSpacing: '.12em', textTransform: 'uppercase', color: 'var(--mut)' }}>{label}</div>
      <div style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: 28, color: 'var(--txt)', marginTop: 6 }}>{value}</div>
      {hint && <div style={{ fontSize: 11.5, color: 'var(--sub)', marginTop: 4, lineHeight: 1.45 }}>{hint}</div>}
    </div>
  );
}

const pct = (v) => (v == null ? '—' : `${Math.round(v * 100)}%`);

const ENDINGS = [
  ['customer_answered', "Customer's answers"],
  ['agent', 'Agent'],
  ['fixed_in_zeno', 'Fixed in Zeno'],
  ['accepted_by_reviewer', 'Accepted by you'],
  ['warning_left_open', 'Warnings left'],
];

/**
 * Minutes per close -- the number the company runs on. Reviewer minutes fall
 * only when more problems end without a reviewer, so that share sits next to
 * the minutes rather than on another screen.
 */
function CloseMetrics({ metrics }) {
  if (!metrics) return null;
  const s = metrics.summary;
  const monthName = (iso) => new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { month: 'short', year: 'numeric' });

  return (
    <div style={{ ...cardBase, marginTop: 14, overflow: 'hidden' }}>
      <div style={{ padding: '14px 18px', borderBottom: '1px solid var(--line2)' }}>
        <div style={{ fontWeight: 700, fontSize: 13.5, color: 'var(--txt)' }}>Minutes per close</div>
        <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 3 }}>
          Signed-off months in the last 90 days, measured from what reviewers actually did.
        </div>
      </div>

      {s.closes === 0 ? (
        <div style={{ padding: '16px 18px', fontSize: 13, color: 'var(--sub)', lineHeight: 1.6 }}>
          No months signed off yet. The first three real closes set the baseline everything else is measured against.
        </div>
      ) : (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(130px,1fr))', gap: 12, padding: 14 }}>
            <Stat label="Closes" value={s.closes} />
            <Stat label="Median minutes" value={s.median_reviewer_minutes} hint={`p90 ${s.p90_reviewer_minutes}`} />
            <Stat label="Days to close" value={s.median_days_to_close} hint="Median, from month end" />
            <Stat label="Without you" value={pct(s.handled_without_reviewer)} hint="Problems ended with no reviewer" />
            <Stat label="Customer answers" value={pct(s.customer_answer_rate)} hint="Of what Zeno asked" />
          </div>
          <div style={{ padding: '0 18px 12px', display: 'flex', gap: 16, flexWrap: 'wrap', fontSize: 12, color: 'var(--sub)' }}>
            {ENDINGS.map(([key, label]) => (
              <span key={key}>{label}: <strong style={{ color: 'var(--txt)' }}>{s.ended[key]}</strong></span>
            ))}
            <span>Filed by agent: <strong style={{ color: 'var(--txt)' }}>{s.filed_by_agent}</strong></span>
            {s.reopened > 0 && <span style={{ color: '#F2616B' }}>Reopened: {s.reopened}</span>}
          </div>
          <div style={{ overflowX: 'auto', borderTop: '1px solid var(--line2)' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12.5 }}>
              <thead>
                <tr style={{ textAlign: 'left', color: 'var(--mut)', font: "600 10px 'JetBrains Mono',monospace", letterSpacing: '.08em', textTransform: 'uppercase' }}>
                  <th style={{ padding: '10px 14px' }}>Customer</th>
                  <th style={{ padding: '10px 14px' }}>Month</th>
                  <th style={{ padding: '10px 14px' }}>Minutes</th>
                  <th style={{ padding: '10px 14px' }}>Days</th>
                  <th style={{ padding: '10px 14px' }}>Problems</th>
                  <th style={{ padding: '10px 14px' }}>Customer / agent / Zeno / you</th>
                  <th style={{ padding: '10px 14px' }}>Answered</th>
                </tr>
              </thead>
              <tbody>
                {metrics.closes.map((c) => (
                  <tr key={c.period_id} style={{ borderTop: '1px solid var(--line2)', color: 'var(--sub)' }}>
                    <td style={{ padding: '10px 14px', color: 'var(--txt)' }}>{c.customer_email}</td>
                    <td style={{ padding: '10px 14px', whiteSpace: 'nowrap' }}>{monthName(c.month)}{c.reopened ? ' · reopened' : ''}</td>
                    <td style={{ padding: '10px 14px', color: 'var(--txt)', fontFamily: "'JetBrains Mono',monospace" }}>{c.reviewer_minutes}</td>
                    <td style={{ padding: '10px 14px' }}>{c.days_to_close}</td>
                    <td style={{ padding: '10px 14px' }}>{c.exceptions}</td>
                    <td style={{ padding: '10px 14px', fontFamily: "'JetBrains Mono',monospace" }}>
                      {c.ended.customer_answered} / {c.ended.agent} / {c.ended.fixed_in_zeno} / {c.ended.accepted_by_reviewer}
                    </td>
                    <td style={{ padding: '10px 14px' }}>{c.asked ? `${c.answered} of ${c.asked}` : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

/**
 * What reading documents costs, from the tokens each model call used. Cost per
 * receipt is the denominator of the whole plan; the share that needed the
 * strong model is the lever routing pulls.
 */
function ModelCosts({ costs }) {
  if (!costs) return null;
  const receipts = costs.purposes?.receipt_extraction;
  const questions = costs.purposes?.close_questions;
  const money = (v) => (v == null ? '—' : v < 0.01 ? `$${v.toFixed(4)}` : `$${v.toFixed(2)}`);

  return (
    <div style={{ ...cardBase, marginTop: 14, overflow: 'hidden' }}>
      <div style={{ padding: '14px 18px', borderBottom: '1px solid var(--line2)' }}>
        <div style={{ fontWeight: 700, fontSize: 13.5, color: 'var(--txt)' }}>AI cost</div>
        <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 3 }}>Last 30 days, from the tokens each call actually used.</div>
      </div>
      {!receipts && !questions ? (
        <div style={{ padding: '16px 18px', fontSize: 13, color: 'var(--sub)' }}>No model calls in the last 30 days.</div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(130px,1fr))', gap: 12, padding: 14 }}>
          <Stat label="Receipts read" value={receipts?.subjects ?? 0} />
          <Stat label="Cost per receipt" value={money(receipts?.cost_per_subject_usd)} />
          <Stat label="Needed strong model" value={pct(receipts?.escalation_rate)} hint="Includes queue retries" />
          <Stat label="Close questions" value={money(questions?.cost_usd)} hint={`${questions?.calls ?? 0} calls`} />
          <Stat label="Total" value={money(costs.total_usd)} />
        </div>
      )}
      {costs.unpriced_calls > 0 && (
        <div style={{ padding: '0 18px 14px', fontSize: 12, color: '#F2616B' }}>
          {costs.unpriced_calls} call{costs.unpriced_calls === 1 ? '' : 's'} used a model with no price on file, so the totals above are low. Add it to utils/model_costs.py.
        </div>
      )}
    </div>
  );
}

const formField = { background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 8, padding: '7px 9px', color: 'var(--txt)', fontFamily: 'inherit', fontSize: 12.5 };
const linkButton = { fontWeight: 600, fontSize: 12, color: 'var(--accTxt)', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'inherit', padding: 0 };

/** A change that needs a written reason before it happens. */
function ReasonForm({ intro, placeholder, confirmLabel, onSubmit, onCancel }) {
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const short = reason.trim().length < 10;

  const submit = async () => {
    setBusy(true);
    try {
      await onSubmit(reason.trim());
    } catch (err) {
      toast.error(err.response?.data?.message || 'That did not go through.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ display: 'grid', gap: 8, maxWidth: 560 }}>
      <div style={{ fontSize: 12.5, color: 'var(--sub)', lineHeight: 1.5 }}>{intro}</div>
      <textarea rows={2} value={reason} onChange={(e) => setReason(e.target.value)} placeholder={placeholder}
        style={{ ...formField, resize: 'vertical' }} />
      <div style={{ display: 'flex', gap: 8 }}>
        <button type="button" disabled={busy || short} onClick={submit}
          style={{ fontWeight: 700, fontSize: 12, color: '#fff', background: 'var(--accD)', border: 'none', borderRadius: 8, padding: '7px 13px', cursor: busy || short ? 'not-allowed' : 'pointer', opacity: busy || short ? 0.55 : 1, fontFamily: 'inherit' }}>
          {confirmLabel}
        </button>
        <button type="button" onClick={onCancel}
          style={{ fontWeight: 600, fontSize: 12, color: 'var(--sub)', background: 'transparent', border: '1px solid var(--chipbd)', borderRadius: 8, padding: '7px 13px', cursor: 'pointer', fontFamily: 'inherit' }}>
          Cancel
        </button>
      </div>
    </div>
  );
}

/**
 * The people who close customers' months. Each sees only the customers
 * assigned here -- least access, because every business's books are someone's
 * private finances.
 */
function ReviewersCard({ reviewers, users, onChange }) {
  const [selected, setSelected] = useState({});
  const [ending, setEnding] = useState(null);
  const booksCustomers = users.filter((u) => u.plan_tier === 'books');

  const assign = async (reviewerId) => {
    try {
      await adminAPI.assignCustomer(reviewerId, selected[reviewerId]);
      toast.success('Customer assigned.');
      setSelected((s) => ({ ...s, [reviewerId]: '' }));
      onChange();
    } catch (err) {
      toast.error(err.response?.data?.message || 'Could not assign that customer.');
    }
  };

  return (
    <div style={{ ...cardBase, marginTop: 14, overflow: 'hidden' }}>
      <div style={{ padding: '14px 18px', borderBottom: '1px solid var(--line2)' }}>
        <div style={{ fontWeight: 700, fontSize: 13.5, color: 'var(--txt)' }}>Reviewers</div>
        <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 3 }}>
          People who close customers&apos; months. Each sees only the customers assigned to them, and never their own books.
        </div>
      </div>
      {reviewers.length === 0 ? (
        <div style={{ padding: '14px 18px', fontSize: 13, color: 'var(--sub)', lineHeight: 1.6 }}>
          No reviewers yet — founders review every customer. Use “Make reviewer” in the accounts list to add someone.
        </div>
      ) : reviewers.map((r) => {
        const available = booksCustomers.filter((u) => u.id !== r.user_id && !r.customers.some((c) => c.user_id === u.id));
        return (
          <div key={r.user_id} style={{ padding: '12px 18px', borderTop: '1px solid var(--line2)', display: 'grid', gap: 9 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', gap: 10, flexWrap: 'wrap', alignItems: 'baseline' }}>
              <div>
                <span style={{ fontWeight: 600, fontSize: 13, color: 'var(--txt)' }}>{r.full_name || r.email}</span>
                <span style={{ font: "500 10.5px 'JetBrains Mono',monospace", color: 'var(--mut)', marginLeft: 8 }}>{r.email}</span>
              </div>
              <button type="button" onClick={() => setEnding({ reviewerId: r.user_id, all: true })} style={linkButton}>Remove reviewer</button>
            </div>
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', fontSize: 12, color: 'var(--sub)' }}>
              {r.customers.length === 0 ? 'No customers assigned.' : r.customers.map((c) => (
                <span key={c.user_id} style={{ background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 999, padding: '3px 10px', display: 'inline-flex', gap: 8, alignItems: 'center' }}>
                  <span style={{ color: 'var(--txt)' }}>{c.email}</span>
                  <button type="button" aria-label={`Stop ${r.email} reviewing ${c.email}`}
                    onClick={() => setEnding({ reviewerId: r.user_id, customerId: c.user_id, email: c.email })}
                    style={{ ...linkButton, color: 'var(--sub)' }}>✕</button>
                </span>
              ))}
            </div>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <select value={selected[r.user_id] || ''} onChange={(e) => setSelected((s) => ({ ...s, [r.user_id]: e.target.value }))} style={formField}>
                <option value="">{available.length ? 'Assign a Zeno Books customer…' : 'No Books customers to assign'}</option>
                {available.map((u) => <option key={u.id} value={u.id}>{u.email}</option>)}
              </select>
              <button type="button" disabled={!selected[r.user_id]} onClick={() => assign(r.user_id)}
                style={{ fontWeight: 600, fontSize: 12, color: 'var(--accTxt)', background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 8, padding: '6px 12px', cursor: selected[r.user_id] ? 'pointer' : 'not-allowed', opacity: selected[r.user_id] ? 1 : 0.55, fontFamily: 'inherit' }}>
                Assign
              </button>
            </div>
            {ending?.reviewerId === r.user_id && (
              <ReasonForm
                intro={ending.all
                  ? `Remove ${r.email} as a reviewer. Every customer assignment ends with it.`
                  : `Stop ${r.email} reviewing ${ending.email}.`}
                placeholder="Why? This goes on the record."
                confirmLabel={ending.all ? 'Remove reviewer' : 'End assignment'}
                onCancel={() => setEnding(null)}
                onSubmit={async (reason) => {
                  if (ending.all) await adminAPI.revokeReviewer(r.user_id, reason);
                  else await adminAPI.unassignCustomer(r.user_id, ending.customerId, reason);
                  toast.success('Done.');
                  setEnding(null);
                  onChange();
                }} />
            )}
          </div>
        );
      })}
    </div>
  );
}

function PilotForm({ user, mode, onDone, onCancel }) {
  const [tier, setTier] = useState('books');
  const [days, setDays] = useState(90);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  // Set when Zeno Books does not fit this business: going ahead needs its own reason.
  const [overrideNeeded, setOverrideNeeded] = useState(user.books_fit !== 'eligible');
  const [override, setOverride] = useState('');
  const needsOverride = mode === 'start' && tier === 'books' && overrideNeeded;
  const short = reason.trim().length < 10 || (needsOverride && override.trim().length < 10);

  const submit = async () => {
    setBusy(true);
    try {
      if (mode === 'start') {
        await adminAPI.startPilot(user.id, {
          tier, days: Number(days), reason: reason.trim(),
          ...(needsOverride ? { override_reason: override.trim() } : {}),
        });
      } else {
        await adminAPI.endPilot(user.id, reason.trim());
      }
      toast.success(mode === 'start' ? 'Pilot started.' : 'Pilot ended.');
      onDone();
    } catch (err) {
      if (err.response?.data?.needs_override) setOverrideNeeded(true);
      toast.error(err.response?.data?.message || 'Could not change the pilot.');
    } finally {
      setBusy(false);
    }
  };

  const field = { background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 8, padding: '7px 9px', color: 'var(--txt)', fontFamily: 'inherit', fontSize: 12.5 };

  return (
    <div style={{ display: 'grid', gap: 8, maxWidth: 560 }}>
      <div style={{ fontSize: 12.5, color: 'var(--sub)', lineHeight: 1.5 }}>
        {mode === 'start'
          ? `Give ${user.email} a plan for a fixed time, with no billing. They are counted as a pilot, never as paying, and it ends on its own.`
          : `End ${user.email}'s pilot now. They go back to the free plan.`}
      </div>
      {mode === 'start' && (
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <select value={tier} onChange={(e) => setTier(e.target.value)} style={field}>
            <option value="books">Zeno Books</option>
            <option value="tax">Zeno Tax</option>
          </select>
          <label style={{ fontSize: 12.5, color: 'var(--sub)', display: 'flex', gap: 6, alignItems: 'center' }}>
            for
            <input type="number" min={1} max={180} value={days} onChange={(e) => setDays(e.target.value)} style={{ ...field, width: 72 }} />
            days
          </label>
        </div>
      )}
      <textarea rows={2} value={reason} onChange={(e) => setReason(e.target.value)}
        placeholder={mode === 'start' ? 'Why? For example: "First real close, August books for a design studio."' : 'Why is this pilot ending early?'}
        style={{ ...field, resize: 'vertical' }} />
      {needsOverride && (
        <>
          <div style={{ fontSize: 12.5, color: 'var(--warn)', lineHeight: 1.5 }}>
            {user.books_fit === 'unknown'
              ? 'This business has not answered the Zeno Books questions yet.'
              : 'By its own answers, this business is not a Zeno Books fit.'} Going ahead needs a reason, kept on the grant.
          </div>
          <textarea rows={2} value={override} onChange={(e) => setOverride(e.target.value)}
            placeholder='Why go ahead? For example: "Two contractors on payroll; testing how the close handles it."'
            style={{ ...field, resize: 'vertical' }} />
        </>
      )}
      <div style={{ display: 'flex', gap: 8 }}>
        <button type="button" disabled={busy || short} onClick={submit}
          style={{ fontWeight: 700, fontSize: 12, color: '#fff', background: 'var(--accD)', border: 'none', borderRadius: 8, padding: '7px 13px', cursor: busy || short ? 'not-allowed' : 'pointer', opacity: busy || short ? 0.55 : 1, fontFamily: 'inherit' }}>
          {mode === 'start' ? 'Start pilot' : 'End pilot'}
        </button>
        <button type="button" onClick={onCancel}
          style={{ fontWeight: 600, fontSize: 12, color: 'var(--sub)', background: 'transparent', border: '1px solid var(--chipbd)', borderRadius: 8, padding: '7px 13px', cursor: 'pointer', fontFamily: 'inherit' }}>
          Cancel
        </button>
      </div>
    </div>
  );
}

export default function Admin() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [forbidden, setForbidden] = useState(false);
  const [overview, setOverview] = useState(null);
  const [users, setUsers] = useState([]);
  const [showTest, setShowTest] = useState(false);
  const [closes, setCloses] = useState(null);
  const [costs, setCosts] = useState(null);
  const [pilotFor, setPilotFor] = useState(null); // { id, mode }
  const [staffFor, setStaffFor] = useState(null);
  const [staff, setStaff] = useState([]);
  const signedInAs = getUser()?.email;

  const loadAdmin = (includeTest = showTest) => {
    setLoading(true);
    setError('');
    return Promise.all([
      adminAPI.overview(),
      adminAPI.users(200, includeTest),
      // The close numbers are useful, not essential: a failure there must not
      // take the rest of the page down with it.
      adminAPI.closes(90, includeTest).catch(() => ({ data: null })),
      adminAPI.modelCosts(30).catch(() => ({ data: null })),
      adminAPI.staff().catch(() => ({ data: null })),
    ])
      .then(([ov, us, cl, mc, st]) => {
        setOverview(ov.data);
        setUsers(us.data?.users || []);
        setCloses(cl.data);
        setCosts(mc.data);
        setStaff(st.data?.reviewers || []);
      })
      .catch((err) => {
        if (err.response?.status === 403) {
          setForbidden(true);
          toast.error('Admin access only for founder emails.');
          return;
        }
        if (err.response?.status === 404) {
          setError('Admin API not deployed yet. Redeploy the API, then refresh.');
          return;
        }
        setError(err.response?.data?.message || 'Could not load admin data.');
        toast.error('Could not load admin data.');
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    setForbidden(false);
    loadAdmin(showTest);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [showTest]);

  const t = overview?.totals;

  const kindBadge = (kind) => {
    if (kind === 'founder') return { label: 'You', color: '#0E8C80', bg: 'rgba(14,140,128,.12)' };
    if (kind === 'test') return { label: 'Test', color: '#9AA9AB', bg: 'var(--chip)' };
    return { label: 'Customer', color: '#1F9D6B', bg: 'rgba(31,157,107,.12)' };
  };

  if (forbidden) {
    return (
      <ScreenWrap width={640}>
        <PageHeader title="Founder admin" subtitle="Access restricted to founder accounts." />
        <div style={{ ...cardBase, marginTop: 22, padding: '20px 22px', lineHeight: 1.6, color: 'var(--sub)' }}>
          <p style={{ margin: 0 }}>
            Signed in as <strong style={{ color: 'var(--txt)' }}>{signedInAs || 'unknown'}</strong>.
            This page is only for the emails listed in <code>ADMIN_EMAILS</code>.
          </p>
          <button type="button" onClick={() => navigate('/dashboard')} style={{ marginTop: 16, fontWeight: 600, fontSize: 13, color: 'var(--accTxt)', background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 8, padding: '8px 14px', cursor: 'pointer', fontFamily: 'inherit' }}>
            Back to dashboard
          </button>
        </div>
      </ScreenWrap>
    );
  }

  if (error) {
    return (
      <ScreenWrap width={640}>
        <PageHeader title="Founder admin" subtitle="Could not load admin data." />
        <div style={{ ...cardBase, marginTop: 22, padding: '20px 22px', lineHeight: 1.6, color: 'var(--sub)' }}>
          <p style={{ margin: 0 }}>{error}</p>
          <button type="button" onClick={() => window.location.reload()} style={{ marginTop: 16, fontWeight: 600, fontSize: 13, color: '#fff', background: 'var(--accD)', border: 'none', borderRadius: 8, padding: '8px 14px', cursor: 'pointer', fontFamily: 'inherit' }}>
            Retry
          </button>
        </div>
      </ScreenWrap>
    );
  }

  return (
    <ScreenWrap width={980}>
      <PageHeader
        title="Founder admin"
        subtitle="Real signed-up users from your database — Google Analytics only shows anonymous traffic."
      />

      {loading ? (
        <div style={{ ...cardBase, marginTop: 22, padding: 24, color: 'var(--sub)' }}>Loading users…</div>
      ) : (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(140px,1fr))', gap: 12, marginTop: 22 }}>
            <Stat label="Real customers" value={t?.real_customers ?? '—'} hint="Not you or test junk" />
            <Stat label="Your accounts" value={t?.founder_accounts ?? '—'} hint="Founder emails" />
            <Stat label="Test accounts" value={t?.test_accounts ?? '—'} hint="Dev/QA signups" />
            <Stat label="Paying" value={t?.pro ?? '—'} />
            <Stat label="Pilots" value={t?.pilots ?? '—'} hint="Free for a fixed time" />
            <Stat label="Area 44 waitlist" value={t?.area44_waitlist ?? '—'} />
          </div>

          <CloseMetrics metrics={closes} />
          <ModelCosts costs={costs} />
          <ReviewersCard reviewers={staff} users={users} onChange={() => loadAdmin(showTest)} />

          <div style={{ ...cardBase, marginTop: 14, overflow: 'hidden' }}>
            <div style={{ padding: '14px 18px', borderBottom: '1px solid var(--line2)', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
              <div style={{ fontWeight: 700, fontSize: 13.5, color: 'var(--txt)' }}>
                Accounts ({users.length}{showTest ? ', incl. test' : ''})
              </div>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5, color: 'var(--sub)', cursor: 'pointer', userSelect: 'none' }}>
                <input type="checkbox" checked={showTest} onChange={(e) => setShowTest(e.target.checked)} />
                Show test/dev accounts
              </label>
            </div>
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12.5 }}>
                <thead>
                  <tr style={{ textAlign: 'left', color: 'var(--mut)', font: "600 10px 'JetBrains Mono',monospace", letterSpacing: '.08em', textTransform: 'uppercase' }}>
                    <th style={{ padding: '10px 14px' }}>User</th>
                    <th style={{ padding: '10px 14px' }}>Plan</th>
                    <th style={{ padding: '10px 14px' }}>Receipts</th>
                    <th style={{ padding: '10px 14px' }}>AI scans (mo)</th>
                    <th style={{ padding: '10px 14px' }}>Signed up</th>
                    <th style={{ padding: '10px 14px' }}>Last active</th>
                    <th style={{ padding: '10px 14px' }}>Pilot</th>
                    <th style={{ padding: '10px 14px' }}>Staff</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((u) => {
                    const badge = kindBadge(u.signup_kind);
                    const paying = !u.is_pilot && u.plan_tier && u.plan_tier !== 'free';
                    return (
                    <Fragment key={u.id}>
                    <tr style={{ borderTop: '1px solid var(--line2)' }}>
                      <td style={{ padding: '11px 14px', color: 'var(--txt)' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                          <span style={{ fontWeight: 600 }}>{u.full_name || '—'}</span>
                          <span style={{ font: "700 9px 'JetBrains Mono',monospace", textTransform: 'uppercase', color: badge.color, background: badge.bg, padding: '2px 7px', borderRadius: 999 }}>{badge.label}</span>
                        </div>
                        <div style={{ font: "500 10.5px 'JetBrains Mono',monospace", color: 'var(--mut)', marginTop: 2 }}>{u.email}</div>
                      </td>
                      <td style={{ padding: '11px 14px' }}>
                        <span style={{
                          fontWeight: 700,
                          fontSize: 11,
                          color: u.plan_tier && u.plan_tier !== 'free' ? '#1F9D6B' : 'var(--sub)',
                          textTransform: 'uppercase',
                        }}>
                          {u.plan_tier || u.subscription_status}{u.is_pilot ? ' · pilot' : ''}
                        </span>
                        <div style={{ fontSize: 11, color: u.books_fit === 'not_eligible' ? 'var(--warn)' : 'var(--mut)', marginTop: 2 }}>
                          Books fit: {u.books_fit === 'eligible' ? 'yes' : u.books_fit === 'not_eligible' ? 'no' : 'not answered'}
                        </div>
                        {u.is_pilot && u.pilot_ends_at && (
                          <div style={{ fontSize: 11, color: 'var(--sub)', marginTop: 2 }}>until {new Date(u.pilot_ends_at).toLocaleDateString()}</div>
                        )}
                      </td>
                      <td style={{ padding: '11px 14px', color: 'var(--sub)' }}>{u.receipt_count}</td>
                      <td style={{ padding: '11px 14px', color: 'var(--sub)' }}>{u.ai_scans_used_this_month ?? '—'}</td>
                      <td style={{ padding: '11px 14px', color: 'var(--sub)', whiteSpace: 'nowrap' }}>
                        {u.signed_up_at ? new Date(u.signed_up_at).toLocaleDateString() : '—'}
                      </td>
                      <td style={{ padding: '11px 14px', whiteSpace: 'nowrap' }}>
                        <span style={{ color: u.active_last_30_days ? '#1F9D6B' : 'var(--mut)' }}>
                          {u.last_activity_at ? new Date(u.last_activity_at).toLocaleDateString() : '—'}
                        </span>
                      </td>
                      <td style={{ padding: '11px 14px', whiteSpace: 'nowrap' }}>
                        {paying ? (
                          <span style={{ color: 'var(--mut)' }}>Paying</span>
                        ) : (
                          <button type="button"
                            onClick={() => setPilotFor(pilotFor?.id === u.id ? null : { id: u.id, mode: u.is_pilot ? 'end' : 'start' })}
                            style={{ fontWeight: 600, fontSize: 12, color: 'var(--accTxt)', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'inherit', padding: 0 }}>
                            {u.is_pilot ? 'End pilot' : 'Start pilot'}
                          </button>
                        )}
                      </td>
                      <td style={{ padding: '11px 14px', whiteSpace: 'nowrap' }}>
                        {u.signup_kind === 'founder' ? (
                          <span style={{ color: 'var(--mut)' }}>Founder</span>
                        ) : u.is_reviewer ? (
                          <span style={{ color: 'var(--accTxt)', fontWeight: 600 }}>Reviewer</span>
                        ) : (
                          <button type="button" onClick={() => setStaffFor(staffFor === u.id ? null : u.id)} style={linkButton}>
                            Make reviewer
                          </button>
                        )}
                      </td>
                    </tr>
                    {pilotFor?.id === u.id && (
                      <tr>
                        <td colSpan={8} style={{ padding: '4px 14px 16px', background: 'var(--hov)' }}>
                          <PilotForm user={u} mode={pilotFor.mode} onCancel={() => setPilotFor(null)}
                            onDone={() => { setPilotFor(null); loadAdmin(showTest); }} />
                        </td>
                      </tr>
                    )}
                    {staffFor === u.id && (
                      <tr>
                        <td colSpan={8} style={{ padding: '4px 14px 16px', background: 'var(--hov)' }}>
                          <ReasonForm
                            intro={`Make ${u.email} a reviewer. They will see only the customers you assign to them, and never their own books.`}
                            placeholder='Why? For example: "Contract bookkeeper for the first pilot closes."'
                            confirmLabel="Make reviewer"
                            onCancel={() => setStaffFor(null)}
                            onSubmit={async (reason) => {
                              await adminAPI.grantReviewer(u.id, reason);
                              toast.success('Reviewer added.');
                              setStaffFor(null);
                              loadAdmin(showTest);
                            }} />
                        </td>
                      </tr>
                    )}
                    </Fragment>
                    );
                  })}
                  {users.length === 0 && (
                    <tr><td colSpan={8} style={{ padding: 20, color: 'var(--sub)', textAlign: 'center' }}>No real customers yet — keep shipping.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </ScreenWrap>
  );
}
