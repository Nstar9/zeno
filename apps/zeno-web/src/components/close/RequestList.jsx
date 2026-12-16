import { useRef, useState } from 'react';

import { formatLongDate } from '../../utils/formatters';

/**
 * What Zeno is asking a customer to close a month, one item at a time.
 *
 * Shared by the no-sign-in page behind the link in a message and by the Books
 * screen, so a question looks and works the same wherever it is answered.
 *
 * Built for a phone, one-handed: the likely answer is already selected, the
 * primary action is one tap, and a receipt photo goes straight from the
 * camera roll. Every item also offers a way to explain instead, because "I do
 * not have it" is a real answer and the reviewer needs to hear it.
 */

const MIN_NOTE = 8;
const todayIso = () => new Date().toISOString().slice(0, 10);

const button = (primary, disabled) => ({
  font: `${primary ? 700 : 600} 13px 'Hanken Grotesk',system-ui,sans-serif`,
  background: primary ? 'var(--acc)' : 'transparent',
  color: primary ? 'var(--onAcc)' : 'var(--txt)',
  border: primary ? 'none' : '1px solid var(--chipbd)',
  padding: '9px 14px',
  borderRadius: 9,
  cursor: disabled ? 'not-allowed' : 'pointer',
  opacity: disabled ? 0.55 : 1,
  minHeight: 38,
});

const linkButton = {
  font: "600 12.5px 'Hanken Grotesk',system-ui,sans-serif",
  background: 'none',
  border: 'none',
  color: 'var(--accTxt)',
  padding: '9px 2px',
  cursor: 'pointer',
};

const field = {
  width: '100%',
  boxSizing: 'border-box',
  background: 'var(--chip)',
  border: '1px solid var(--chipbd)',
  borderRadius: 9,
  padding: '10px 11px',
  color: 'var(--txt)',
  fontFamily: 'inherit',
  fontSize: 14,
};

const FIELD_LABELS = { vendor: 'Vendor', amount: 'Amount', date: 'Date' };

function answeredText(item) {
  if (item.status === 'settled') return 'Sorted.';
  const r = item.response || {};
  if (r.receipt_added) return 'Receipt added. Zeno is reading it.';
  if (r.action === 'explain') return `Sent to your reviewer: “${r.note}”`;
  if (r.action === 'category') return `Filed as ${r.value}.`;
  if (r.action === 'flow' || r.action === 'invoice') {
    const choice = (item.choices || []).find((c) => c.value === r.value);
    return `Saved: ${choice ? choice.label : r.value}.`;
  }
  if (r.action === 'confirm') return 'Confirmed.';
  if (r.action === 'fields') return 'Details saved.';
  return 'Answered.';
}

function Choices({ item, value, onChange }) {
  const stacked = item.type === 'flow' || item.type === 'invoice';
  return (
    <div role="radiogroup" aria-label={item.question}
      style={{ display: 'flex', flexDirection: stacked ? 'column' : 'row', flexWrap: 'wrap', gap: 7, marginTop: 11 }}>
      {item.choices.map((c) => {
        const on = value === c.value;
        return (
          <button key={c.value} type="button" role="radio" aria-checked={on} onClick={() => onChange(c.value)}
            style={{
              font: "600 13px 'Hanken Grotesk',system-ui,sans-serif",
              textAlign: 'left',
              color: on ? 'var(--accTxt)' : 'var(--txt)',
              background: on ? 'var(--accSoft)' : 'var(--chip)',
              border: `1px solid ${on ? 'var(--accBd)' : 'var(--chipbd)'}`,
              padding: '9px 12px',
              borderRadius: 9,
              cursor: 'pointer',
              minHeight: 38,
            }}>
            {c.label}
          </button>
        );
      })}
    </div>
  );
}

function RequestItem({ item, onAnswer, onUpload }) {
  const initialMode = item.type === 'fields' ? 'fields' : 'main';
  const [mode, setMode] = useState(initialMode);
  const [value, setValue] = useState(item.proposal?.value || '');
  const [note, setNote] = useState('');
  const [values, setValues] = useState({
    vendor: item.vendor || '',
    amount: item.amount != null ? String(item.amount) : '',
    date: item.date || '',
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const fileRef = useRef(null);

  const submit = async (fn) => {
    setBusy(true);
    setError('');
    try {
      await fn();
    } catch (err) {
      setError(err.response?.data?.message || 'That did not go through. Please try again.');
    } finally {
      setBusy(false);
    }
  };

  const open = item.status === 'open';
  const fieldsShown = item.fields?.length ? item.fields : ['vendor', 'amount', 'date'];
  const proposalLabel = item.proposal
    ? ((item.choices || []).find((c) => c.value === item.proposal.value)?.label || item.proposal.value)
    : null;

  const saveFields = () => {
    const body = {};
    fieldsShown.forEach((f) => {
      const v = String(values[f] || '').trim();
      if (!v) return;
      if (item.type === 'confirm') {
        const original = f === 'amount' ? (item.amount != null ? String(item.amount) : '') : (item[f] || '');
        if (v !== original) body[f] = v;
      } else {
        body[f] = v;
      }
    });
    if (!Object.keys(body).length) {
      setError(item.type === 'confirm'
        ? 'Change a detail, or go back and confirm it is right.'
        : 'Fill this in to continue.');
      return;
    }
    submit(() => onAnswer(item.id, { action: 'fields', values: body }));
  };

  return (
    <div style={{ padding: '16px 18px', borderBottom: '1px solid var(--line2)', opacity: item.status === 'settled' ? 0.6 : 1 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, alignItems: 'baseline' }}>
        <span style={{ fontWeight: 650, fontSize: 14.5, color: 'var(--txt)', minWidth: 0, overflowWrap: 'anywhere' }}>
          {item.vendor || 'Untitled'}
        </span>
        <span style={{ font: "600 13.5px 'JetBrains Mono',monospace", color: 'var(--txt)', whiteSpace: 'nowrap' }}>
          {item.amount_text || '—'}
        </span>
      </div>
      <div style={{ fontSize: 12.5, color: 'var(--sub)', marginTop: 3 }}>
        {item.date ? formatLongDate(item.date) : 'No date'}
        {item.blocking && open ? ' · needed to close the month' : ''}
      </div>
      <div style={{ fontSize: 14, color: 'var(--txt)', marginTop: 9, lineHeight: 1.5 }}>{item.question}</div>
      {item.kind === 'evidence_mismatch' && item.receipt_amount_text && (
        <div style={{ fontSize: 12.5, color: 'var(--sub)', marginTop: 4 }}>
          The receipt says {item.receipt_amount_text}; the charge was {item.amount_text}.
        </div>
      )}

      {!open ? (
        <div style={{ fontSize: 13, color: item.status === 'settled' ? 'var(--sub)' : 'var(--accTxt)', marginTop: 9, lineHeight: 1.5, overflowWrap: 'anywhere' }}>
          {answeredText(item)}
        </div>
      ) : mode === 'explain' ? (
        <div style={{ marginTop: 11 }}>
          <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={3} autoFocus maxLength={500}
            aria-label="Explanation for your reviewer"
            placeholder={item.type === 'evidence'
              ? 'What was it for? For example: "Parking at a client site, paid cash."'
              : 'Tell your reviewer what this is.'}
            style={{ ...field, resize: 'vertical' }} />
          <div style={{ display: 'flex', gap: 8, marginTop: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            <button type="button" disabled={busy || note.trim().length < MIN_NOTE}
              onClick={() => submit(() => onAnswer(item.id, { action: 'explain', note: note.trim() }))}
              style={button(true, busy || note.trim().length < MIN_NOTE)}>
              {busy ? 'Sending…' : 'Send to my reviewer'}
            </button>
            <button type="button" onClick={() => { setMode(initialMode); setError(''); }} style={linkButton}>Back</button>
          </div>
        </div>
      ) : mode === 'fields' ? (
        <div style={{ marginTop: 11, display: 'grid', gap: 9 }}>
          {fieldsShown.map((f) => (
            <label key={f} style={{ display: 'grid', gap: 4, fontSize: 12, color: 'var(--sub)' }}>
              {FIELD_LABELS[f]}
              <input
                type={f === 'date' ? 'date' : 'text'}
                inputMode={f === 'amount' ? 'decimal' : undefined}
                max={f === 'date' ? todayIso() : undefined}
                value={values[f]}
                onChange={(e) => setValues((v) => ({ ...v, [f]: e.target.value }))}
                placeholder={f === 'amount' ? '0.00' : undefined}
                style={field}
              />
            </label>
          ))}
          <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            <button type="button" disabled={busy} onClick={saveFields} style={button(true, busy)}>
              {busy ? 'Saving…' : 'Save'}
            </button>
            {item.type === 'confirm' ? (
              <button type="button" onClick={() => { setMode('main'); setError(''); }} style={linkButton}>Back</button>
            ) : (
              <button type="button" onClick={() => { setMode('explain'); setError(''); }} style={linkButton}>Explain instead</button>
            )}
          </div>
        </div>
      ) : item.type === 'evidence' ? (
        <div style={{ display: 'flex', gap: 8, marginTop: 11, flexWrap: 'wrap', alignItems: 'center' }}>
          <button type="button" disabled={busy} onClick={() => fileRef.current?.click()} style={button(true, busy)}>
            {busy ? 'Uploading…' : 'Add photo or PDF'}
          </button>
          <button type="button" onClick={() => setMode('explain')} style={button(false, false)}>I don&apos;t have it</button>
          <input ref={fileRef} type="file" accept="image/*,application/pdf" hidden
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = '';
              if (file) submit(() => onUpload(item.id, file));
            }} />
        </div>
      ) : item.type === 'confirm' ? (
        <div style={{ display: 'flex', gap: 8, marginTop: 11, flexWrap: 'wrap' }}>
          <button type="button" disabled={busy} onClick={() => submit(() => onAnswer(item.id, { action: 'confirm' }))} style={button(true, busy)}>
            Yes, it&apos;s right
          </button>
          <button type="button" onClick={() => setMode('fields')} style={button(false, false)}>No, fix it</button>
        </div>
      ) : (
        <div>
          {item.proposal && (
            <div style={{ fontSize: 12.5, color: 'var(--sub)', marginTop: 9, lineHeight: 1.5 }}>
              Zeno suggests <strong style={{ color: 'var(--txt)' }}>{proposalLabel}</strong>
              {item.proposal.reason ? ` — ${item.proposal.reason}` : '.'}
            </div>
          )}
          <Choices item={item} value={value} onChange={setValue} />
          <div style={{ display: 'flex', gap: 8, marginTop: 10, alignItems: 'center', flexWrap: 'wrap' }}>
            <button type="button" disabled={busy || !value}
              onClick={() => submit(() => onAnswer(item.id, { action: item.type, value }))}
              style={button(true, busy || !value)}>
              {busy ? 'Saving…' : 'Save'}
            </button>
            <button type="button" onClick={() => setMode('explain')} style={linkButton}>Not sure? Explain instead</button>
          </div>
        </div>
      )}

      {error && (
        <div role="alert" style={{ fontSize: 12.5, color: '#F2616B', marginTop: 8, lineHeight: 1.5 }}>{error}</div>
      )}
    </div>
  );
}

export default function RequestList({ items, onAnswer, onUpload }) {
  const [showSettled, setShowSettled] = useState(false);
  const active = (items || []).filter((i) => i.status !== 'settled');
  const settled = (items || []).filter((i) => i.status === 'settled');

  return (
    <div>
      {active.map((item) => (
        // Keyed on status too, so an item that comes back starts fresh.
        <RequestItem key={`${item.id}-${item.status}`} item={item} onAnswer={onAnswer} onUpload={onUpload} />
      ))}
      {settled.length > 0 && (
        <>
          <button type="button" onClick={() => setShowSettled((v) => !v)}
            style={{ display: 'block', width: '100%', textAlign: 'left', padding: '13px 18px', background: 'transparent', border: 'none', cursor: 'pointer', fontFamily: 'inherit', color: 'var(--sub)', fontSize: 13 }}>
            {showSettled ? 'Hide' : 'Show'} {settled.length} sorted item{settled.length === 1 ? '' : 's'}
          </button>
          {showSettled && settled.map((item) => (
            <RequestItem key={`${item.id}-${item.status}`} item={item} onAnswer={onAnswer} onUpload={onUpload} />
          ))}
        </>
      )}
    </div>
  );
}
