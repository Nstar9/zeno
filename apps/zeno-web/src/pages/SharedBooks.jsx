import { useCallback, useEffect, useState } from 'react';

import api from '../services/api';
import { useTheme } from '../contexts/ThemeContext';
import { cardBase } from '../components/console/styles';

/**
 * A year of books, shared with an accountant. No sign-in.
 *
 * The link is zeno.example.com/accountant#<token>. The token stays in the fragment,
 * which browsers never send to a server, and goes to the API in a header -- so
 * it never reaches a request log, analytics or a Referer. Read-only: the
 * accountant sees the year and the documents behind it, and can change nothing.
 */

const TOKEN_HEADER = 'X-Share-Token';

function readToken() {
  try {
    return decodeURIComponent((window.location.hash || '').replace(/^#/, '')).trim();
  } catch {
    return '';
  }
}

function usePrivatePage() {
  useEffect(() => {
    const previousTitle = document.title;
    document.title = 'Shared books';
    const metas = [['robots', 'noindex, nofollow'], ['referrer', 'no-referrer']].map(([name, content]) => {
      const meta = document.createElement('meta');
      meta.name = name;
      meta.content = content;
      document.head.appendChild(meta);
      return meta;
    });
    return () => {
      metas.forEach((m) => m.remove());
      document.title = previousTitle;
    };
  }, []);
}

const money = (value, currency = 'USD') => {
  try {
    return new Intl.NumberFormat('en-US', { style: 'currency', currency }).format(value ?? 0);
  } catch {
    return `${(value ?? 0).toFixed(2)} ${currency}`;
  }
};

const heading = { fontFamily: "'Bricolage Grotesque',system-ui,sans-serif", fontWeight: 700, color: 'var(--hd)', margin: 0 };
const sub = { fontSize: 13.5, color: 'var(--sub)', lineHeight: 1.55, margin: 0 };
const th = { textAlign: 'left', padding: '9px 12px', font: "600 10px 'JetBrains Mono',monospace", letterSpacing: '.08em', textTransform: 'uppercase', color: 'var(--mut)', whiteSpace: 'nowrap' };
const td = { padding: '9px 12px', borderTop: '1px solid var(--line2)', fontSize: 13, color: 'var(--txt)', verticalAlign: 'top' };
const num = { ...td, textAlign: 'right', fontFamily: "'JetBrains Mono',monospace", whiteSpace: 'nowrap' };

function Section({ title, note, children }) {
  return (
    <section style={{ ...cardBase, marginTop: 14, overflow: 'hidden' }}>
      <div style={{ padding: '14px 16px', borderBottom: '1px solid var(--line2)' }}>
        <h2 style={{ ...heading, fontSize: 15 }}>{title}</h2>
        {note && <p style={{ ...sub, fontSize: 12.5, marginTop: 4 }}>{note}</p>}
      </div>
      {children}
    </section>
  );
}

function Table({ head, rows, empty }) {
  if (!rows.length) return <p style={{ ...sub, padding: '12px 16px' }}>{empty}</p>;
  return (
    <div style={{ overflowX: 'auto' }}>
      <table style={{ width: '100%', borderCollapse: 'collapse' }}>
        <thead><tr>{head.map(([label, right]) => <th key={label} style={{ ...th, textAlign: right ? 'right' : 'left' }}>{label}</th>)}</tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
  );
}

export default function SharedBooks() {
  usePrivatePage();
  const { isDark } = useTheme();
  const [token] = useState(readToken);
  const [data, setData] = useState(null);
  const [state, setState] = useState('loading'); // loading | ready | missing | gone | error
  const [message, setMessage] = useState('');
  const [receipts, setReceipts] = useState(null);
  const [receiptsBusy, setReceiptsBusy] = useState(false);
  const [downloading, setDownloading] = useState(false);

  const headers = { [TOKEN_HEADER]: token };

  const fail = (err) => {
    const status = err.response?.status;
    setMessage(err.response?.data?.message || '');
    setState(status === 404 ? 'missing' : status === 410 ? 'gone' : 'error');
  };

  const load = useCallback(async () => {
    if (!token) { setState('missing'); return; }
    setState('loading');
    try {
      const { data: books } = await api.get('/shared/books', { headers: { [TOKEN_HEADER]: token } });
      setData(books);
      setState('ready');
    } catch (err) {
      fail(err);
    }
  }, [token]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { load(); }, [load]);

  const loadReceipts = async (page) => {
    setReceiptsBusy(true);
    try {
      const { data: pageData } = await api.get('/shared/receipts', { headers, params: { page } });
      setReceipts(pageData);
    } catch (err) {
      fail(err);
    } finally {
      setReceiptsBusy(false);
    }
  };

  const download = async () => {
    setDownloading(true);
    try {
      const res = await api.get('/shared/books.xlsx', { headers, responseType: 'blob' });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement('a');
      a.href = url;
      a.download = `accountant-package-${data.year}.xlsx`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      fail(err);
    } finally {
      setDownloading(false);
    }
  };

  const shell = (children) => (
    <div className="zeno-console" data-theme={isDark ? 'dark' : 'light'} style={{ minHeight: '100vh' }}>
      <main style={{ maxWidth: 960, margin: '0 auto', padding: '28px 16px 64px' }}>
        <p style={{ font: "600 12px 'JetBrains Mono',monospace", letterSpacing: '.16em', color: 'var(--accTxt)', margin: '0 0 22px' }}>ZENO</p>
        {children}
      </main>
    </div>
  );

  if (state === 'loading') return shell(<p style={sub}>Loading the books…</p>);
  if (state !== 'ready') {
    const title = state === 'missing' ? 'This link does not work' : state === 'gone' ? 'This link has ended' : 'Something went wrong';
    const body = state === 'error'
      ? 'The books could not be loaded just now. Try again in a moment.'
      : message || 'Ask the person who sent it for a new link.';
    return shell(
      <div>
        <h1 style={{ ...heading, fontSize: 26 }}>{title}</h1>
        <p style={{ ...sub, fontSize: 15, marginTop: 8 }}>{body}</p>
      </div>,
    );
  }

  const s = data.summary;
  const pages = receipts ? Math.max(1, Math.ceil(receipts.total / receipts.per_page)) : 1;

  return shell(
    <>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 14, flexWrap: 'wrap', alignItems: 'flex-end' }}>
        <div>
          <h1 style={{ ...heading, fontSize: 26 }}>{data.prepared_for} — {data.year}</h1>
          <p style={{ ...sub, marginTop: 6 }}>
            Shared with {data.label}. Read-only. This link works until {new Date(data.expires_at).toLocaleDateString()}.
          </p>
        </div>
        <button type="button" onClick={download} disabled={downloading}
          style={{ font: "700 13px 'Hanken Grotesk',system-ui,sans-serif", background: 'var(--acc)', color: 'var(--onAcc)', border: 'none', padding: '10px 16px', borderRadius: 9, cursor: 'pointer', opacity: downloading ? 0.6 : 1 }}>
          {downloading ? 'Preparing…' : 'Download workbook (.xlsx)'}
        </button>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(180px,1fr))', gap: 12, marginTop: 18 }}>
        {[['Gross business income', s.business_income], ['Total expenses', s.total_expenses],
          ['Deductible expenses', s.potential_deductions], ['Net profit or loss', s.net_profit]].map(([label, value]) => (
          <div key={label} style={{ ...cardBase, padding: '14px 16px' }}>
            <div style={{ font: "600 10px 'JetBrains Mono',monospace", letterSpacing: '.1em', textTransform: 'uppercase', color: 'var(--mut)' }}>{label}</div>
            <div style={{ font: "700 20px 'JetBrains Mono',monospace", color: 'var(--txt)', marginTop: 6 }}>{money(value)}</div>
          </div>
        ))}
      </div>
      <p style={{ ...sub, fontSize: 12.5, marginTop: 10 }}>
        {s.receipts} receipts: {s.with_document} with a document, {s.confirmed} confirmed by the owner. Meals are limited to 50%.
      </p>

      <Section title={`By ${data.line_label}`} note={`How the expenses map to ${data.form}.`}>
        <Table head={[[data.line_label], ['Description'], ['Deductible', true], ['Spent', true]]} empty="No expenses recorded."
          rows={data.lines.map((l) => (
            <tr key={`${l.line}-${l.label}`}><td style={td}>{l.line}</td><td style={td}>{l.label}</td><td style={num}>{money(l.deductible)}</td><td style={num}>{money(l.spent)}</td></tr>
          ))} />
      </Section>

      {data.closed_months.length > 0 && (
        <Section title="Months signed off by a reviewer" note="The numbers as they stood when each month was closed.">
          <Table head={[['Month'], ['Signed off'], ['Income', true], ['Expenses', true]]} empty=""
            rows={data.closed_months.map((m) => (
              <tr key={m.month}><td style={td}>{m.month}</td><td style={td}>{m.closed_at ? new Date(m.closed_at).toLocaleDateString() : '—'}</td><td style={num}>{money(m.income)}</td><td style={num}>{money(m.expenses)}</td></tr>
            ))} />
        </Section>
      )}

      <Section title="Not settled yet" note="What the numbers above still depend on.">
        <Table head={[['What'], ['Item'], ['Amount', true], ['Why it matters']]}
          empty="Nothing outstanding — every deposit classified and every charge matched."
          rows={data.needs_attention.map((n, i) => (
            <tr key={i}><td style={td}>{n.what}</td><td style={td}>{n.item}</td><td style={num}>{money(n.amount)}</td><td style={{ ...td, color: 'var(--sub)' }}>{n.why}</td></tr>
          ))} />
      </Section>

      <Section title="Business income" note="Deposits classified as business income, and who decided.">
        <Table head={[['Date'], ['Description'], ['Amount', true], ['Classified by'], ['Why']]} empty="No business income recorded."
          rows={data.income.map((r, i) => (
            <tr key={i}><td style={td}>{r.date}</td><td style={td}>{r.description}</td><td style={num}>{money(r.amount)}</td><td style={td}>{r.classified_by}</td><td style={{ ...td, color: 'var(--sub)' }}>{r.why}</td></tr>
          ))} />
      </Section>

      <Section title="Kept out of income" note="Shown so nothing is silently missing.">
        <Table head={[['Date'], ['Description'], ['Amount', true], ['Treated as'], ['Why']]} empty="Nothing excluded."
          rows={data.excluded.map((r, i) => (
            <tr key={i}><td style={td}>{r.date}</td><td style={td}>{r.description}</td><td style={num}>{money(r.amount)}</td><td style={td}>{r.treated_as}</td><td style={{ ...td, color: 'var(--sub)' }}>{r.why}</td></tr>
          ))} />
      </Section>

      <Section title="Receipts" note="Document links expire after a few minutes; reopen this page for fresh ones.">
        {!receipts ? (
          <div style={{ padding: '12px 16px' }}>
            <button type="button" onClick={() => loadReceipts(1)} disabled={receiptsBusy}
              style={{ font: "600 13px 'Hanken Grotesk',system-ui,sans-serif", background: 'transparent', color: 'var(--txt)', border: '1px solid var(--chipbd)', padding: '8px 14px', borderRadius: 8, cursor: 'pointer' }}>
              {receiptsBusy ? 'Loading…' : `Show all ${s.receipts} receipts`}
            </button>
          </div>
        ) : (
          <>
            <Table head={[['Date'], ['Vendor'], ['Amount', true], ['Category'], [data.line_label], ['Confirmed'], ['Document']]} empty="No receipts."
              rows={receipts.receipts.map((r, i) => (
                <tr key={i}>
                  <td style={td}>{r.date}</td><td style={td}>{r.vendor}</td><td style={num}>{money(r.amount, r.currency)}</td>
                  <td style={td}>{r.category}</td><td style={td}>{r.line}</td><td style={td}>{r.confirmed ? 'Yes' : 'No'}</td>
                  <td style={td}>{r.document_url
                    ? <a href={r.document_url} target="_blank" rel="noopener noreferrer" style={{ color: 'var(--accTxt)', fontWeight: 600 }}>View</a>
                    : <span style={{ color: 'var(--mut)' }}>None</span>}</td>
                </tr>
              ))} />
            {pages > 1 && (
              <div style={{ display: 'flex', gap: 10, alignItems: 'center', padding: '10px 16px', borderTop: '1px solid var(--line2)' }}>
                <button type="button" disabled={receiptsBusy || receipts.page <= 1} onClick={() => loadReceipts(receipts.page - 1)}>Previous</button>
                <span style={{ fontSize: 12.5, color: 'var(--sub)' }}>Page {receipts.page} of {pages}</span>
                <button type="button" disabled={receiptsBusy || receipts.page >= pages} onClick={() => loadReceipts(receipts.page + 1)}>Next</button>
              </div>
            )}
          </>
        )}
      </Section>

      <p style={{ ...sub, fontSize: 12, marginTop: 20 }}>{data.disclaimer}</p>
    </>,
  );
}
