import { useCallback, useEffect, useRef, useState } from 'react';
import toast from 'react-hot-toast';

import api from '../services/api';
import { Card, CardTitle } from './console/ui';
import { formatCurrency, formatLongDate } from '../utils/formatters';

/**
 * TDS: tax a customer's clients already deducted and paid on their behalf.
 *
 * Deposits arrive net of it, so it changes both ends of the estimate -- the
 * receipts are grossed back up, and the credit comes off the tax. The record
 * of it is Form 26AS; a customer uploads the text or CSV export, or types in
 * one deductor's figures by hand.
 */

const field = {
  background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 8,
  padding: '8px 10px', color: 'var(--txt)', fontFamily: 'inherit', fontSize: 13,
};
const button = (primary) => ({
  font: `${primary ? 700 : 600} 12.5px 'Hanken Grotesk',system-ui,sans-serif`,
  background: primary ? 'var(--acc)' : 'transparent',
  color: primary ? 'var(--onAcc)' : 'var(--txt)',
  border: primary ? 'none' : '1px solid var(--chipbd)',
  padding: '8px 13px', borderRadius: 8, cursor: 'pointer',
});

export default function TdsCard({ year, yearLabel, currency, onChange }) {
  const fmt = (a) => formatCurrency(a, currency);
  const [credits, setCredits] = useState(null);
  const [mode, setMode] = useState(null); // null | 'manual' | 'import'
  const [form, setForm] = useState({ deductor_name: '', tds_deducted: '', amount_paid: '', section: '194J' });
  const [pasted, setPasted] = useState('');
  const [busy, setBusy] = useState(false);
  const fileRef = useRef(null);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get('/account/tds', { params: { year } });
      setCredits(data);
    } catch {
      setCredits(null);
    }
  }, [year]);

  useEffect(() => { load(); }, [load]);

  const done = async (message) => {
    toast.success(message);
    setMode(null);
    setForm({ deductor_name: '', tds_deducted: '', amount_paid: '', section: '194J' });
    setPasted('');
    await load();
    onChange?.();
  };

  const addManual = async () => {
    setBusy(true);
    try {
      await api.post('/account/tds', { ...form, year });
      await done('TDS recorded.');
    } catch (err) {
      toast.error(err.response?.data?.message || 'Could not record that.');
    } finally {
      setBusy(false);
    }
  };

  const importText = async (text, file) => {
    setBusy(true);
    try {
      let res;
      if (file) {
        const body = new FormData();
        body.append('file', file);
        body.append('year', String(year));
        res = await api.post('/account/tds/import', body, { headers: { 'Content-Type': 'multipart/form-data' } });
      } else {
        res = await api.post('/account/tds/import', { text, year });
      }
      const { added, already_recorded: skipped } = res.data;
      await done(added ? `${added} entr${added === 1 ? 'y' : 'ies'} added${skipped ? `, ${skipped} already recorded` : ''}.`
        : 'Everything in that file was already recorded.');
    } catch (err) {
      toast.error(err.response?.data?.message || 'Could not read that file.');
    } finally {
      setBusy(false);
    }
  };

  const remove = async (entry) => {
    try {
      const { data } = await api.delete(`/account/tds/${entry.id}`, { params: { year } });
      setCredits(data);
      onChange?.();
    } catch {
      toast.error('Could not remove that entry.');
    }
  };

  if (!credits) return null;

  return (
    <Card style={{ marginTop: 12, padding: 0 }}>
      <div style={{ padding: '16px 20px', borderBottom: '1px solid var(--line2)' }}>
        <CardTitle>TDS your clients already deducted</CardTitle>
        <p style={{ fontSize: 12.5, color: 'var(--sub)', margin: '6px 0 0', lineHeight: 1.55 }}>
          Clients deduct tax before paying you and deposit it against your PAN. It counts against your tax for {yearLabel}.
          Download Form 26AS as Text or CSV from TRACES and upload it here, or add a deductor by hand.
        </p>
        <div style={{ display: 'flex', gap: 24, marginTop: 14, flexWrap: 'wrap' }}>
          <div>
            <div style={{ font: "600 9px 'JetBrains Mono',monospace", letterSpacing: '.12em', textTransform: 'uppercase', color: 'var(--mut)' }}>TDS credit</div>
            <div style={{ font: "600 15px 'JetBrains Mono',monospace", color: 'var(--txt)', marginTop: 5 }}>{fmt(credits.total)}</div>
          </div>
          <div>
            <div style={{ font: "600 9px 'JetBrains Mono',monospace", letterSpacing: '.12em', textTransform: 'uppercase', color: 'var(--mut)' }}>On payments of</div>
            <div style={{ font: "600 15px 'JetBrains Mono',monospace", color: 'var(--txt)', marginTop: 5 }}>{fmt(credits.amount_paid)}</div>
          </div>
        </div>
        <div style={{ display: 'flex', gap: 8, marginTop: 14, flexWrap: 'wrap' }}>
          <button type="button" onClick={() => fileRef.current?.click()} disabled={busy} style={button(true)}>
            {busy ? 'Reading…' : 'Upload Form 26AS'}
          </button>
          <button type="button" onClick={() => setMode(mode === 'import' ? null : 'import')} style={button(false)}>Paste instead</button>
          <button type="button" onClick={() => setMode(mode === 'manual' ? null : 'manual')} style={button(false)}>Add by hand</button>
          <input ref={fileRef} type="file" accept=".txt,.csv,text/plain,text/csv" hidden
            onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) importText(null, f); }} />
        </div>

        {mode === 'import' && (
          <div style={{ marginTop: 12, display: 'grid', gap: 8 }}>
            <textarea rows={5} value={pasted} onChange={(e) => setPasted(e.target.value)}
              placeholder="Paste the contents of the Form 26AS text or CSV file here."
              style={{ ...field, width: '100%', boxSizing: 'border-box', fontFamily: "'JetBrains Mono',monospace", fontSize: 12, resize: 'vertical' }} />
            <button type="button" disabled={busy || pasted.trim().length < 20} onClick={() => importText(pasted)}
              style={{ ...button(true), justifySelf: 'start', opacity: busy || pasted.trim().length < 20 ? 0.55 : 1 }}>
              Read it
            </button>
          </div>
        )}

        {mode === 'manual' && (
          <div style={{ marginTop: 12, display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(150px,1fr))', gap: 8 }}>
            <input value={form.deductor_name} onChange={(e) => setForm({ ...form, deductor_name: e.target.value })}
              placeholder="Who deducted it (client)" aria-label="Deductor" style={field} />
            <input value={form.tds_deducted} onChange={(e) => setForm({ ...form, tds_deducted: e.target.value })}
              placeholder="TDS deducted" inputMode="decimal" aria-label="TDS deducted" style={field} />
            <input value={form.amount_paid} onChange={(e) => setForm({ ...form, amount_paid: e.target.value })}
              placeholder="Amount paid (optional)" inputMode="decimal" aria-label="Amount paid" style={field} />
            <select value={form.section} onChange={(e) => setForm({ ...form, section: e.target.value })} aria-label="Section" style={field}>
              {['194J', '194C', '194H', '194I', '194Q', '194O', '192', '194A', ''].map((s) => (
                <option key={s || 'none'} value={s}>{s || 'Section unknown'}</option>
              ))}
            </select>
            <button type="button" disabled={busy || !form.deductor_name.trim() || !form.tds_deducted} onClick={addManual}
              style={{ ...button(true), opacity: busy || !form.deductor_name.trim() || !form.tds_deducted ? 0.55 : 1 }}>
              Record
            </button>
          </div>
        )}
      </div>

      {credits.entries.length > 0 && credits.entries.map((entry) => (
        <div key={entry.id} style={{ padding: '11px 20px', borderBottom: '1px solid var(--line2)', display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
          <div style={{ flex: '1 1 220px', minWidth: 0 }}>
            <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--txt)' }}>{entry.deductor_name}</div>
            <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 2 }}>
              {[entry.section, entry.deductor_tan, entry.transaction_date ? formatLongDate(entry.transaction_date) : null,
                entry.amount_paid != null ? `on ${fmt(entry.amount_paid)}` : null,
                entry.source === 'manual' ? 'added by hand' : entry.source === 'invoice' ? 'expected from an invoice paid net of tax — Form 26AS will confirm it' : 'from Form 26AS'].filter(Boolean).join(' · ')}
            </div>
          </div>
          <span style={{ font: "600 13px 'JetBrains Mono',monospace", color: 'var(--txt)' }}>{fmt(entry.tds_deducted)}</span>
          <button type="button" onClick={() => remove(entry)} aria-label={`Remove ${entry.deductor_name}`}
            style={{ background: 'none', border: 'none', color: 'var(--mut)', cursor: 'pointer', fontSize: 14 }}>✕</button>
        </div>
      ))}
    </Card>
  );
}
