import { useCallback, useEffect, useMemo, useState } from 'react';
import toast from 'react-hot-toast';

import api from '../services/api';
import { usePreferences } from '../contexts/PreferencesContext';
import { formatCurrency as formatCurrencyUtil, formatLongDate } from '../utils/formatters';
import { PageHeader, Card, CardTitle, ScreenWrap } from '../components/console/ui';
import { monoLabel } from '../components/console/styles';

/**
 * Invoices: who owes what, and the invoice itself.
 *
 * The income side of the books. An invoice gets its number when it is
 * issued and is frozen from then on; money against it is recorded here by
 * hand or arrives on its own when a bank deposit matches. The link to the
 * client is shown once, when the invoice is issued.
 */

const field = {
  background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 8,
  padding: '8px 10px', color: 'var(--txt)', fontFamily: 'inherit', fontSize: 13, width: '100%', boxSizing: 'border-box',
};
const mono = { ...field, fontFamily: "'JetBrains Mono',monospace" };
const btn = {
  font: "700 13px 'Hanken Grotesk',system-ui,sans-serif", background: 'var(--acc)', color: 'var(--onAcc)',
  border: 'none', padding: '9px 14px', borderRadius: 9, cursor: 'pointer',
};
const ghost = { ...btn, background: 'transparent', color: 'var(--accTxt)', border: '1px solid var(--accBd)', fontWeight: 600 };
const danger = { ...ghost, color: '#B03A2E', borderColor: 'rgba(176,58,46,.4)' };
const th = { textAlign: 'left', padding: '9px 12px', font: "600 10px 'JetBrains Mono',monospace", letterSpacing: '.08em', textTransform: 'uppercase', color: 'var(--mut)', whiteSpace: 'nowrap' };
const td = { padding: '10px 12px', borderTop: '1px solid var(--line2)', fontSize: 13, color: 'var(--txt)', verticalAlign: 'top' };
const num = { ...td, textAlign: 'right', fontFamily: "'JetBrains Mono',monospace", whiteSpace: 'nowrap' };

const STATUS_LABEL = { draft: 'Draft', issued: 'Sent', paid: 'Paid', void: 'Void' };
const SUPPLY_LABEL = { intra: 'CGST + SGST', inter: 'IGST', none: 'No GST' };

const today = () => new Date().toISOString().slice(0, 10);
const plusDays = (iso, days) => {
  const d = new Date(`${iso}T00:00:00`);
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
};

function Pill({ status, overdue }) {
  const tone = overdue ? ['rgba(176,58,46,.12)', '#B03A2E'] : status === 'paid' ? ['rgba(31,157,107,.12)', 'var(--accTxt)']
    : status === 'void' ? ['var(--line2)', 'var(--mut)'] : status === 'draft' ? ['var(--chip)', 'var(--sub)'] : ['rgba(14,124,107,.10)', 'var(--accTxt)'];
  return (
    <span style={{ font: "600 10px 'JetBrains Mono',monospace", letterSpacing: '.06em', textTransform: 'uppercase', background: tone[0], color: tone[1], padding: '3px 8px', borderRadius: 6 }}>
      {overdue ? 'Overdue' : STATUS_LABEL[status] || status}
    </span>
  );
}

function CustomerForm({ meta, onSaved, onCancel }) {
  const indian = meta?.seller?.country === 'IN';
  const [c, setC] = useState({ name: '', email: '', tax_id: '', state_code: meta?.seller?.state_code || '', address: '', country: meta?.seller?.country || 'US' });
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setC((x) => ({ ...x, [k]: e.target.value }));
  const save = async () => {
    setBusy(true);
    try {
      const { data } = await api.post('/invoices/customers', c);
      onSaved(data.customer);
    } catch (err) {
      toast.error(err.response?.data?.message || 'Could not save the customer.');
    } finally {
      setBusy(false);
    }
  };
  return (
    <div style={{ display: 'grid', gap: 8, padding: 12, border: '1px dashed var(--chipbd)', borderRadius: 10 }}>
      <input placeholder="Customer name" value={c.name} onChange={set('name')} style={field} />
      <input placeholder="Email (optional)" value={c.email} onChange={set('email')} style={field} />
      {indian ? (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
          <input placeholder="GSTIN (optional)" value={c.tax_id} onChange={set('tax_id')} style={mono} maxLength={15} />
          <select value={c.state_code} onChange={set('state_code')} style={field}>
            <option value="">State</option>
            {(meta.states || []).map((s) => <option key={s.code} value={s.code}>{s.code} · {s.name}</option>)}
          </select>
        </div>
      ) : (
        <input placeholder="Tax id (optional)" value={c.tax_id} onChange={set('tax_id')} style={mono} />
      )}
      <textarea placeholder="Address (optional)" value={c.address} onChange={set('address')} rows={2} style={field} />
      <div style={{ display: 'flex', gap: 8 }}>
        <button type="button" onClick={save} disabled={busy || !c.name.trim()} style={{ ...btn, opacity: busy || !c.name.trim() ? 0.6 : 1 }}>Save customer</button>
        <button type="button" onClick={onCancel} style={ghost}>Cancel</button>
      </div>
    </div>
  );
}

function InvoiceForm({ meta, customers, onCustomerAdded, onSaved, onCancel, fmt }) {
  const gst = meta?.gst_applies;
  const [customerId, setCustomerId] = useState(customers[0]?.id || '');
  const [newCustomer, setNewCustomer] = useState(customers.length === 0);
  const [issueDate, setIssueDate] = useState(today());
  const [dueDate, setDueDate] = useState(plusDays(today(), 30));
  const [place, setPlace] = useState('');
  const [notes, setNotes] = useState('');
  const [lines, setLines] = useState([{ description: '', hsn_sac: '', quantity: 1, unit_price: '', tax_rate: gst ? 18 : 0 }]);
  const [busy, setBusy] = useState(false);

  const customer = customers.find((c) => c.id === customerId);
  useEffect(() => { if (customer?.state_code) setPlace(customer.state_code); }, [customer]);

  const setLine = (i, k) => (e) => setLines((ls) => ls.map((l, j) => (j === i ? { ...l, [k]: e.target.value } : l)));
  const totals = useMemo(() => {
    const subtotal = lines.reduce((s, l) => s + (Number(l.quantity) || 0) * (Number(l.unit_price) || 0), 0);
    const tax = gst ? lines.reduce((s, l) => s + (Number(l.quantity) || 0) * (Number(l.unit_price) || 0) * (Number(l.tax_rate) || 0) / 100, 0) : 0;
    return { subtotal, tax, total: subtotal + tax };
  }, [lines, gst]);

  const save = async (issue) => {
    setBusy(true);
    try {
      const { data } = await api.post('/invoices', {
        customer_id: customerId, issue_date: issueDate, due_date: dueDate, place_of_supply: place || null, notes,
        lines: lines.filter((l) => l.description.trim() || l.unit_price),
      });
      onSaved(data.invoice, issue);
    } catch (err) {
      toast.error(err.response?.data?.message || 'Could not save the invoice.');
      setBusy(false);
    }
  };

  return (
    <Card style={{ marginTop: 12, padding: '16px 20px' }}>
      <CardTitle>New invoice</CardTitle>
      <div style={{ display: 'grid', gap: 12, marginTop: 12 }}>
        <label style={{ display: 'grid', gap: 6, fontSize: 13, color: 'var(--txt)' }}>
          Customer
          {newCustomer ? (
            <CustomerForm meta={meta} onSaved={(c) => { onCustomerAdded(c); setCustomerId(c.id); setNewCustomer(false); }} onCancel={() => setNewCustomer(false)} />
          ) : (
            <div style={{ display: 'flex', gap: 8 }}>
              <select value={customerId} onChange={(e) => setCustomerId(e.target.value)} style={field}>
                {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
              <button type="button" onClick={() => setNewCustomer(true)} style={{ ...ghost, whiteSpace: 'nowrap' }}>New customer</button>
            </div>
          )}
        </label>
        <div style={{ display: 'grid', gridTemplateColumns: gst ? '1fr 1fr 1fr' : '1fr 1fr', gap: 8 }}>
          <label style={{ display: 'grid', gap: 6, fontSize: 13, color: 'var(--txt)' }}>Invoice date
            <input type="date" value={issueDate} onChange={(e) => { setIssueDate(e.target.value); setDueDate(plusDays(e.target.value, 30)); }} style={field} /></label>
          <label style={{ display: 'grid', gap: 6, fontSize: 13, color: 'var(--txt)' }}>Due
            <input type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} style={field} /></label>
          {gst && (
            <label style={{ display: 'grid', gap: 6, fontSize: 13, color: 'var(--txt)' }}>Place of supply
              <select value={place} onChange={(e) => setPlace(e.target.value)} style={field}>
                <option value="">Choose a state</option>
                {(meta.states || []).map((s) => <option key={s.code} value={s.code}>{s.code} · {s.name}</option>)}
              </select></label>
          )}
        </div>

        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead><tr>
              <th style={th}>Description</th>{gst && <th style={th}>HSN/SAC</th>}<th style={th}>Qty</th><th style={th}>Price</th>{gst && <th style={th}>GST %</th>}<th style={{ ...th, textAlign: 'right' }}>Amount</th><th style={th} />
            </tr></thead>
            <tbody>
              {lines.map((l, i) => (
                <tr key={i}>
                  <td style={{ ...td, minWidth: 220 }}><input value={l.description} onChange={setLine(i, 'description')} placeholder="What was done" style={field} /></td>
                  {gst && <td style={td}><input value={l.hsn_sac} onChange={setLine(i, 'hsn_sac')} placeholder="998311" style={{ ...mono, width: 96 }} /></td>}
                  <td style={td}><input value={l.quantity} onChange={setLine(i, 'quantity')} style={{ ...mono, width: 64 }} /></td>
                  <td style={td}><input value={l.unit_price} onChange={setLine(i, 'unit_price')} placeholder="0.00" style={{ ...mono, width: 120 }} /></td>
                  {gst && <td style={td}>
                    <select value={l.tax_rate} onChange={setLine(i, 'tax_rate')} style={{ ...field, width: 84 }}>
                      {(meta.gst_rates || [0, 5, 12, 18, 28]).map((r) => <option key={r} value={r}>{r}%</option>)}
                    </select></td>}
                  <td style={num}>{fmt((Number(l.quantity) || 0) * (Number(l.unit_price) || 0))}</td>
                  <td style={td}>{lines.length > 1 && <button type="button" onClick={() => setLines((ls) => ls.filter((_, j) => j !== i))} style={{ ...ghost, padding: '4px 8px' }}>×</button>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <button type="button" onClick={() => setLines((ls) => [...ls, { description: '', hsn_sac: '', quantity: 1, unit_price: '', tax_rate: gst ? 18 : 0 }])} style={{ ...ghost, justifySelf: 'start' }}>Add a line</button>

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 24, flexWrap: 'wrap' }}>
          {[['Subtotal', totals.subtotal], gst && ['GST', totals.tax], ['Total', totals.total]].filter(Boolean).map(([label, v]) => (
            <div key={label} style={{ textAlign: 'right' }}>
              <div style={{ ...monoLabel, fontSize: 9 }}>{label}</div>
              <div style={{ font: "600 15px 'JetBrains Mono',monospace", color: 'var(--txt)', marginTop: 4 }}>{fmt(v)}</div>
            </div>
          ))}
        </div>
        <textarea placeholder="Notes to the client (optional) — payment terms, bank details, thanks" value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} style={field} />
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button type="button" onClick={() => save(true)} disabled={busy || !customerId} style={{ ...btn, opacity: busy || !customerId ? 0.6 : 1 }}>Issue invoice</button>
          <button type="button" onClick={() => save(false)} disabled={busy || !customerId} style={ghost}>Save as draft</button>
          <button type="button" onClick={onCancel} style={ghost}>Cancel</button>
        </div>
        <p style={{ fontSize: 12, color: 'var(--mut)', margin: 0, lineHeight: 1.5 }}>
          Issuing gives the invoice its number — the next in this year's series — and freezes it. A draft can still change.
        </p>
      </div>
    </Card>
  );
}

function InvoiceDetail({ invoice, link, fmt, onChange, onClose }) {
  const [payment, setPayment] = useState({ amount: '', paid_on: today(), tds_withheld: '', note: '' });
  const [busy, setBusy] = useState(false);
  const [voidReason, setVoidReason] = useState('');
  const set = (k) => (e) => setPayment((p) => ({ ...p, [k]: e.target.value }));
  const f = (v) => formatCurrencyUtil(v, invoice.currency);

  const act = async (fn, done) => {
    setBusy(true);
    try {
      const { data } = await fn();
      onChange(data.invoice, data.link);
      if (done) toast.success(done);
    } catch (err) {
      toast.error(err.response?.data?.message || 'That did not work.');
    } finally {
      setBusy(false);
    }
  };
  const copy = async (text) => {
    try { await navigator.clipboard.writeText(text); toast.success('Copied.'); } catch { /* shown on screen */ }
  };
  const pdf = async () => {
    try {
      const res = await api.get(`/invoices/${invoice.id}/pdf`, { responseType: 'blob' });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement('a');
      a.href = url; a.download = `${(invoice.number || 'draft').replace(/\//g, '-')}.pdf`; a.click();
      URL.revokeObjectURL(url);
    } catch { toast.error('Could not build the PDF.'); }
  };

  return (
    <Card style={{ marginTop: 12, padding: '16px 20px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, alignItems: 'baseline', flexWrap: 'wrap' }}>
        <div>
          <CardTitle>{invoice.number || 'Draft invoice'} <Pill status={invoice.status} overdue={invoice.overdue} /></CardTitle>
          <div style={{ fontSize: 13, color: 'var(--sub)', marginTop: 4 }}>
            {invoice.customer.name} · {formatLongDate(invoice.issue_date)} · due {formatLongDate(invoice.due_date)}
            {invoice.supply_type !== 'none' ? ` · ${SUPPLY_LABEL[invoice.supply_type]}${invoice.place_of_supply_name ? ` (${invoice.place_of_supply_name})` : ''}` : ''}
          </div>
        </div>
        <button type="button" onClick={onClose} style={ghost}>Close</button>
      </div>

      {link && (
        <div style={{ marginTop: 12, background: 'rgba(31,157,107,.08)', border: '1px solid rgba(31,157,107,.3)', borderRadius: 10, padding: '12px 14px' }}>
          <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--txt)' }}>Issued. Send your client this link — it is shown only now.</div>
          <div style={{ display: 'flex', gap: 8, marginTop: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            <code style={{ ...mono, flex: 1, minWidth: 240, wordBreak: 'break-all', fontSize: 12 }}>{link}</code>
            <button type="button" onClick={() => copy(link)} style={btn}>Copy</button>
          </div>
        </div>
      )}

      <div style={{ overflowX: 'auto', marginTop: 12 }}>
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead><tr><th style={th}>Description</th>{invoice.supply_type !== 'none' && <th style={th}>HSN/SAC</th>}<th style={{ ...th, textAlign: 'right' }}>Qty</th><th style={{ ...th, textAlign: 'right' }}>Price</th>{invoice.supply_type !== 'none' && <th style={{ ...th, textAlign: 'right' }}>GST</th>}<th style={{ ...th, textAlign: 'right' }}>Amount</th></tr></thead>
          <tbody>
            {invoice.lines.map((l) => (
              <tr key={l.id}>
                <td style={td}>{l.description}</td>
                {invoice.supply_type !== 'none' && <td style={{ ...td, fontFamily: "'JetBrains Mono',monospace" }}>{l.hsn_sac || '—'}</td>}
                <td style={num}>{l.quantity}</td><td style={num}>{f(l.unit_price)}</td>
                {invoice.supply_type !== 'none' && <td style={num}>{l.tax_rate}% · {f(l.tax_amount)}</td>}
                <td style={num}>{f(l.total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 24, flexWrap: 'wrap', marginTop: 12 }}>
        {[['Subtotal', invoice.subtotal], invoice.supply_type === 'intra' && ['CGST', invoice.cgst], invoice.supply_type === 'intra' && ['SGST', invoice.sgst],
          invoice.supply_type === 'inter' && ['IGST', invoice.igst], ['Total', invoice.total],
          invoice.amount_paid > 0 && ['Received', invoice.amount_paid], invoice.tds_withheld > 0 && ['TDS withheld', invoice.tds_withheld],
          invoice.status !== 'draft' && ['Outstanding', invoice.outstanding]].filter(Boolean).map(([label, v]) => (
          <div key={label} style={{ textAlign: 'right' }}>
            <div style={{ ...monoLabel, fontSize: 9 }}>{label}</div>
            <div style={{ font: "600 14px 'JetBrains Mono',monospace", color: 'var(--txt)', marginTop: 4 }}>{f(v)}</div>
          </div>
        ))}
      </div>
      <p style={{ fontSize: 12, color: 'var(--mut)', margin: '8px 0 0' }}>{invoice.amount_in_words}</p>

      {invoice.payments.length > 0 && (
        <div style={{ marginTop: 14 }}>
          <div style={{ ...monoLabel, fontSize: 9 }}>Payments</div>
          {invoice.payments.map((p) => (
            <div key={p.id} style={{ display: 'flex', justifyContent: 'space-between', gap: 12, padding: '8px 0', borderTop: '1px solid var(--line2)', fontSize: 13, color: 'var(--txt)', alignItems: 'center', flexWrap: 'wrap' }}>
              <span>{formatLongDate(p.paid_on)} · {p.source === 'rule' ? 'matched to a bank deposit' : p.source === 'customer' ? 'matched by you' : 'recorded by hand'}{p.note ? ` · ${p.note}` : ''}</span>
              <span style={{ fontFamily: "'JetBrains Mono',monospace" }}>{f(p.amount)}{p.tds_withheld > 0 ? ` + ${f(p.tds_withheld)} TDS` : ''}</span>
              <button type="button" disabled={busy} onClick={() => act(() => api.delete(`/invoices/${invoice.id}/payments/${p.id}`), 'Payment removed.')} style={{ ...ghost, padding: '4px 8px', fontSize: 12 }}>Remove</button>
            </div>
          ))}
        </div>
      )}

      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 16, alignItems: 'center' }}>
        {invoice.status === 'draft' && (
          <>
            <button type="button" disabled={busy} onClick={() => act(() => api.post(`/invoices/${invoice.id}/issue`), 'Issued.')} style={btn}>Issue invoice</button>
            <button type="button" disabled={busy} onClick={() => act(async () => { await api.delete(`/invoices/${invoice.id}`); return { data: { invoice: null } }; }, 'Draft deleted.')} style={danger}>Delete draft</button>
          </>
        )}
        <button type="button" onClick={pdf} style={ghost}>Download PDF</button>
        {invoice.upi_link && invoice.status === 'issued' && <a href={invoice.upi_link} style={{ ...ghost, textDecoration: 'none' }}>UPI link</a>}
      </div>

      {invoice.status === 'issued' && (
        <div style={{ marginTop: 16, display: 'grid', gap: 8 }}>
          <div style={{ ...monoLabel, fontSize: 9 }}>Record a payment</div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 2fr', gap: 8 }}>
            <input placeholder="Amount received" value={payment.amount} onChange={set('amount')} style={mono} />
            <input type="date" value={payment.paid_on} onChange={set('paid_on')} style={field} />
            {invoice.currency === 'INR' ? <input placeholder="TDS withheld" value={payment.tds_withheld} onChange={set('tds_withheld')} style={mono} /> : <span />}
            <input placeholder="Note (optional)" value={payment.note} onChange={set('note')} style={field} />
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <button type="button" disabled={busy || !payment.amount} onClick={() => act(() => api.post(`/invoices/${invoice.id}/payments`, payment).then((r) => { setPayment({ amount: '', paid_on: today(), tds_withheld: '', note: '' }); return r; }), 'Payment recorded.')} style={{ ...btn, opacity: busy || !payment.amount ? 0.6 : 1 }}>Record</button>
          </div>
          <p style={{ fontSize: 12, color: 'var(--mut)', margin: 0, lineHeight: 1.5 }}>
            Bank deposits that match this invoice are recorded on their own when your statement or bank feed comes in. Use this for cash, cheques and anything Zeno cannot see.
          </p>
        </div>
      )}

      {invoice.status === 'issued' && invoice.payments.length === 0 && (
        <div style={{ marginTop: 16, display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          <input placeholder="Why void it? (kept on the record)" value={voidReason} onChange={(e) => setVoidReason(e.target.value)} style={{ ...field, maxWidth: 360 }} />
          <button type="button" disabled={busy || voidReason.trim().length < 3} onClick={() => act(() => api.post(`/invoices/${invoice.id}/void`, { reason: voidReason }), 'Voided.')} style={danger}>Void invoice</button>
        </div>
      )}
      {invoice.status === 'void' && <p style={{ fontSize: 12.5, color: 'var(--mut)', marginTop: 12 }}>Voided {formatLongDate(invoice.voided_at?.slice(0, 10))}: {invoice.void_reason}</p>}
    </Card>
  );
}

export default function Invoices() {
  const { preferences } = usePreferences();
  const [meta, setMeta] = useState(null);
  const [rows, setRows] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [filter, setFilter] = useState('all');
  const [creating, setCreating] = useState(false);
  const [selected, setSelected] = useState(null);
  const [link, setLink] = useState(null);
  const [loading, setLoading] = useState(true);
  const currency = selected?.currency || rows[0]?.currency || meta?.currency || preferences.currency;
  const fmt = (a) => formatCurrencyUtil(a, currency);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [inv, cust] = await Promise.all([api.get('/invoices'), api.get('/invoices/customers')]);
      setMeta(inv.data);
      setRows(inv.data.invoices || []);
      setCustomers(cust.data.customers || []);
    } catch {
      toast.error('Could not load your invoices.');
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const open = async (id) => {
    try {
      const { data } = await api.get(`/invoices/${id}`);
      setSelected(data.invoice);
      setLink(null);
      setCreating(false);
    } catch { toast.error('Could not open that invoice.'); }
  };
  const changed = (invoice, newLink) => {
    setSelected(invoice);
    if (newLink) setLink(newLink);
    load();
  };
  const saved = async (invoice, issue) => {
    setCreating(false);
    if (issue) {
      try {
        const { data } = await api.post(`/invoices/${invoice.id}/issue`);
        setSelected(data.invoice);
        setLink(data.link);
      } catch (err) {
        toast.error(err.response?.data?.message || 'Saved as a draft; it could not be issued.');
        setSelected(invoice);
      }
    } else {
      setSelected(invoice);
    }
    load();
  };

  const shown = rows.filter((r) => filter === 'all' || (filter === 'open' ? r.status === 'issued' : r.status === filter));
  const owed = meta?.receivables;
  const missingSeller = meta && !meta.seller?.name;

  return (
    <ScreenWrap>
      <PageHeader title="Invoices" subtitle="Who owes you, and the invoices behind it. Deposits that match are recorded on their own."
        right={<button type="button" onClick={() => { setCreating(true); setSelected(null); }} style={btn}>New invoice</button>} />

      {owed && (
        <Card style={{ padding: '16px 20px' }}>
          <div style={{ display: 'flex', gap: 28, flexWrap: 'wrap' }}>
            {[['Outstanding', fmt(owed.outstanding)], ['Overdue', fmt(owed.overdue), owed.overdue > 0], ['Open invoices', owed.open_count]].map(([label, value, warn]) => (
              <div key={label}>
                <div style={{ ...monoLabel, fontSize: 9 }}>{label}</div>
                <div style={{ font: "600 20px 'JetBrains Mono',monospace", color: warn ? '#B03A2E' : 'var(--txt)', marginTop: 5 }}>{value}</div>
              </div>
            ))}
          </div>
          {owed.by_customer?.length > 0 && (
            <div style={{ fontSize: 12.5, color: 'var(--sub)', marginTop: 10 }}>
              {owed.by_customer.slice(0, 4).map((b) => `${b.customer} ${fmt(b.outstanding)}`).join(' · ')}
            </div>
          )}
          {missingSeller && <p style={{ fontSize: 12.5, color: 'var(--sub)', margin: '10px 0 0' }}>Add your business name and address in Settings so they appear on the invoice.</p>}
        </Card>
      )}

      {creating && meta && <InvoiceForm meta={meta} customers={customers} fmt={fmt} onCustomerAdded={(c) => setCustomers((cs) => [...cs, c])} onSaved={saved} onCancel={() => setCreating(false)} />}
      {selected && <InvoiceDetail invoice={selected} link={link} fmt={fmt} onChange={changed} onClose={() => { setSelected(null); setLink(null); }} />}

      <Card style={{ marginTop: 12, padding: 0, overflow: 'hidden' }}>
        <div style={{ display: 'flex', gap: 6, padding: '12px 16px', borderBottom: '1px solid var(--line2)', flexWrap: 'wrap' }}>
          {[['all', 'All'], ['open', 'Unpaid'], ['paid', 'Paid'], ['draft', 'Drafts'], ['void', 'Void']].map(([k, label]) => (
            <button key={k} type="button" onClick={() => setFilter(k)} style={{ ...ghost, padding: '5px 10px', fontSize: 12, background: filter === k ? 'var(--accSoft, rgba(14,124,107,.10))' : 'transparent' }}>{label}</button>
          ))}
        </div>
        {loading ? <p style={{ padding: 16, fontSize: 13, color: 'var(--sub)' }}>Loading…</p> : shown.length === 0 ? (
          <p style={{ padding: 16, fontSize: 13.5, color: 'var(--sub)', lineHeight: 1.6 }}>
            No invoices yet. Send one and Zeno will watch your bank for the payment, recognise it even when the client deducts TDS, and keep the GST figures ready for the month.
          </p>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead><tr><th style={th}>Number</th><th style={th}>Customer</th><th style={th}>Date</th><th style={th}>Due</th><th style={th}>Status</th><th style={{ ...th, textAlign: 'right' }}>Total</th><th style={{ ...th, textAlign: 'right' }}>Outstanding</th></tr></thead>
              <tbody>
                {shown.map((r) => (
                  <tr key={r.id} onClick={() => open(r.id)} style={{ cursor: 'pointer' }}>
                    <td style={{ ...td, fontFamily: "'JetBrains Mono',monospace" }}>{r.number || 'Draft'}</td>
                    <td style={td}>{r.customer}</td>
                    <td style={td}>{formatLongDate(r.issue_date)}</td>
                    <td style={td}>{formatLongDate(r.due_date)}</td>
                    <td style={td}><Pill status={r.status} overdue={r.overdue} /></td>
                    <td style={num}>{formatCurrencyUtil(r.total, r.currency)}</td>
                    <td style={num}>{r.status === 'issued' ? formatCurrencyUtil(r.outstanding, r.currency) : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </ScreenWrap>
  );
}
