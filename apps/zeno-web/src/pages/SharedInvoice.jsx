import { useEffect, useState } from 'react';

import api from '../services/api';
import { useTheme } from '../contexts/ThemeContext';
import { cardBase } from '../components/console/styles';

/**
 * One invoice, as the client sees it. No sign-in.
 *
 * The link is zeno.example.com/invoice#<token>. The token stays in the fragment
 * and goes to the API in a header, so it never reaches a request log or a
 * Referer. Read-only: the invoice, the amount due, and how to pay it.
 */

const TOKEN_HEADER = 'X-Invoice-Token';
const API_BASE = (import.meta.env.VITE_API_URL || 'http://localhost:5001').replace(/\/api$/, '');

function readToken() {
  try {
    return decodeURIComponent((window.location.hash || '').replace(/^#/, '')).trim();
  } catch {
    return '';
  }
}

const money = (value, currency = 'USD') => {
  try {
    return new Intl.NumberFormat(currency === 'INR' ? 'en-IN' : 'en-US', { style: 'currency', currency }).format(value ?? 0);
  } catch {
    return `${(value ?? 0).toFixed(2)} ${currency}`;
  }
};
const heading = { fontFamily: "'Bricolage Grotesque',system-ui,sans-serif", fontWeight: 700, color: 'var(--hd)', margin: 0 };
const sub = { fontSize: 13.5, color: 'var(--sub)', lineHeight: 1.55, margin: 0 };
const th = { textAlign: 'left', padding: '9px 12px', font: "600 10px 'JetBrains Mono',monospace", letterSpacing: '.08em', textTransform: 'uppercase', color: 'var(--mut)', whiteSpace: 'nowrap' };
const td = { padding: '9px 12px', borderTop: '1px solid var(--line2)', fontSize: 13, color: 'var(--txt)', verticalAlign: 'top' };
const num = { ...td, textAlign: 'right', fontFamily: "'JetBrains Mono',monospace", whiteSpace: 'nowrap' };
const label = { font: "600 9px 'JetBrains Mono',monospace", letterSpacing: '.1em', textTransform: 'uppercase', color: 'var(--mut)' };

export default function SharedInvoice() {
  const { isDark } = useTheme();
  const [state, setState] = useState({ loading: true, invoice: null, error: null });
  const token = readToken();

  useEffect(() => {
    document.title = 'Invoice';
    const metas = [['robots', 'noindex, nofollow'], ['referrer', 'no-referrer']].map(([name, content]) => {
      const meta = document.createElement('meta');
      meta.name = name; meta.content = content;
      document.head.appendChild(meta);
      return meta;
    });
    return () => metas.forEach((m) => m.remove());
  }, []);

  useEffect(() => {
    if (!token) { setState({ loading: false, invoice: null, error: 'This link is incomplete. Ask the sender for it again.' }); return; }
    api.get('/shared/invoice', { headers: { [TOKEN_HEADER]: token } })
      .then(({ data }) => { setState({ loading: false, invoice: data.invoice, error: null }); document.title = `Invoice ${data.invoice.number}`; })
      .catch((err) => setState({ loading: false, invoice: null, error: err.response?.data?.message || (err.response?.status === 404 ? 'This link does not work. Ask the sender for a new one.' : 'Could not load the invoice.') }));
  }, [token]);

  const pdf = async () => {
    try {
      const res = await api.get('/shared/invoice.pdf', { headers: { [TOKEN_HEADER]: token }, responseType: 'blob' });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement('a');
      a.href = url; a.download = `${state.invoice.number.replace(/\//g, '-')}.pdf`; a.click();
      URL.revokeObjectURL(url);
    } catch { /* the page itself is the fallback */ }
  };

  const inv = state.invoice;
  const gst = inv && inv.supply_type !== 'none';
  return (
    <div className="zeno-console" data-theme={isDark ? 'dark' : 'light'} style={{ minHeight: '100vh', background: 'var(--bg)', padding: '32px 16px' }}>
      <div style={{ maxWidth: 760, margin: '0 auto' }}>
        {state.loading ? <p style={sub}>Loading…</p> : state.error ? (
          <section style={{ ...cardBase, padding: 20 }}><h1 style={{ ...heading, fontSize: 18 }}>Invoice</h1><p style={{ ...sub, marginTop: 8 }}>{state.error}</p></section>
        ) : (
          <section style={{ ...cardBase, padding: 24 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', gap: 16, flexWrap: 'wrap' }}>
              <div>
                <h1 style={{ ...heading, fontSize: 22 }}>{inv.seller.name}</h1>
                {inv.seller.address && <p style={{ ...sub, whiteSpace: 'pre-line', marginTop: 4 }}>{inv.seller.address}</p>}
                {inv.seller.tax_id && <p style={{ ...sub, marginTop: 4 }}>{inv.currency === 'INR' ? 'GSTIN' : 'Tax id'} {inv.seller.tax_id}</p>}
              </div>
              <div style={{ textAlign: 'right' }}>
                <div style={label}>{gst ? 'Tax invoice' : 'Invoice'}</div>
                <div style={{ font: "700 16px 'JetBrains Mono',monospace", color: 'var(--txt)', marginTop: 4 }}>{inv.number}</div>
                <p style={{ ...sub, marginTop: 4 }}>Dated {inv.issue_date} · due {inv.due_date}</p>
                {inv.status === 'paid' && <div style={{ ...label, color: 'var(--accTxt)', marginTop: 6 }}>Paid — thank you</div>}
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', gap: 16, flexWrap: 'wrap', marginTop: 20 }}>
              <div>
                <div style={label}>Bill to</div>
                <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--txt)', marginTop: 4 }}>{inv.customer.name}</div>
                {inv.customer.address && <p style={{ ...sub, whiteSpace: 'pre-line' }}>{inv.customer.address}</p>}
                {inv.customer.tax_id && <p style={sub}>{inv.currency === 'INR' ? 'GSTIN' : 'Tax id'} {inv.customer.tax_id}</p>}
              </div>
              {gst && (
                <div style={{ textAlign: 'right' }}>
                  <div style={label}>Place of supply</div>
                  <p style={{ ...sub, marginTop: 4 }}>{inv.place_of_supply} — {inv.place_of_supply_name}</p>
                  <p style={sub}>{inv.supply_type === 'intra' ? 'CGST + SGST' : 'IGST'}</p>
                </div>
              )}
            </div>

            <div style={{ overflowX: 'auto', marginTop: 20 }}>
              <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                <thead><tr><th style={th}>Description</th>{gst && <th style={th}>HSN/SAC</th>}<th style={{ ...th, textAlign: 'right' }}>Qty</th><th style={{ ...th, textAlign: 'right' }}>Rate</th>{gst && <th style={{ ...th, textAlign: 'right' }}>GST</th>}<th style={{ ...th, textAlign: 'right' }}>Amount</th></tr></thead>
                <tbody>
                  {inv.lines.map((l) => (
                    <tr key={l.id}>
                      <td style={td}>{l.description}</td>
                      {gst && <td style={{ ...td, fontFamily: "'JetBrains Mono',monospace" }}>{l.hsn_sac || '—'}</td>}
                      <td style={num}>{l.quantity}</td><td style={num}>{money(l.unit_price, inv.currency)}</td>
                      {gst && <td style={num}>{l.tax_rate}% · {money(l.tax_amount, inv.currency)}</td>}
                      <td style={num}>{money(l.total, inv.currency)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div style={{ display: 'grid', justifyContent: 'end', gap: 4, marginTop: 14 }}>
              {[['Subtotal', inv.subtotal], inv.supply_type === 'intra' && ['CGST', inv.cgst], inv.supply_type === 'intra' && ['SGST', inv.sgst],
                inv.supply_type === 'inter' && ['IGST', inv.igst], ['Total', inv.total, true],
                inv.amount_paid > 0 && ['Received', -inv.amount_paid], inv.tds_withheld > 0 && ['TDS withheld', -inv.tds_withheld],
                (inv.amount_paid > 0 || inv.tds_withheld > 0) && ['Balance due', inv.outstanding, true]].filter(Boolean).map(([k, v, strong]) => (
                <div key={k} style={{ display: 'flex', justifyContent: 'space-between', gap: 32, fontSize: strong ? 15 : 13, fontWeight: strong ? 700 : 400, color: 'var(--txt)' }}>
                  <span>{k}</span><span style={{ fontFamily: "'JetBrains Mono',monospace" }}>{money(v, inv.currency)}</span>
                </div>
              ))}
            </div>
            <p style={{ ...sub, fontSize: 12, marginTop: 6, textAlign: 'right' }}>{inv.amount_in_words}</p>

            {inv.upi_link && inv.status !== 'paid' && (
              <div style={{ marginTop: 20, padding: 14, border: '1px solid var(--line2)', borderRadius: 10 }}>
                <div style={label}>Pay by UPI</div>
                <p style={{ ...sub, marginTop: 4 }}>{inv.seller.upi_id} — the amount due is filled in. Open this on your phone, or scan the QR in the PDF.</p>
                <a href={inv.upi_link} style={{ display: 'inline-block', marginTop: 8, font: "700 13px 'Hanken Grotesk',system-ui,sans-serif", background: 'var(--acc)', color: 'var(--onAcc)', padding: '9px 14px', borderRadius: 9, textDecoration: 'none' }}>
                  Pay {money(inv.outstanding, inv.currency)}
                </a>
              </div>
            )}

            {inv.notes && <p style={{ ...sub, whiteSpace: 'pre-line', marginTop: 16 }}>{inv.notes}</p>}
            <div style={{ display: 'flex', gap: 10, marginTop: 20, alignItems: 'center', flexWrap: 'wrap' }}>
              <button type="button" onClick={pdf} style={{ font: "600 13px 'Hanken Grotesk',system-ui,sans-serif", background: 'transparent', color: 'var(--accTxt)', border: '1px solid var(--accBd)', padding: '8px 12px', borderRadius: 9, cursor: 'pointer' }}>Download PDF</button>
              <span style={{ ...sub, fontSize: 12 }}>Sent with Zeno.</span>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
