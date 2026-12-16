import { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';

import api from '../services/api';
import { Card, CardTitle } from './console/ui';
import { formatLongDate } from '../utils/formatters';

/**
 * Sending a year of books to an accountant.
 *
 * The link is shown once, when it is made, and never again: only its hash is
 * stored. Every link expires, can be turned off here, and shows how often it
 * has been opened -- so the customer always knows who can see their books.
 */

const DAY_CHOICES = [7, 30, 90];

const field = {
  background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 8,
  padding: '8px 10px', color: 'var(--txt)', fontFamily: 'inherit', fontSize: 13,
};

const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

export default function AccountantSharesCard({ year, yearLabel }) {
  const [shares, setShares] = useState([]);
  const [label, setLabel] = useState('');
  const [shareYear, setShareYear] = useState(year);
  const [days, setDays] = useState(30);
  const [created, setCreated] = useState(null);
  const [busy, setBusy] = useState(false);
  const [downloading, setDownloading] = useState(false);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get('/accountant-shares');
      setShares(data.shares || []);
    } catch {
      setShares([]);
    }
  }, []);

  useEffect(() => { load(); }, [load]);
  useEffect(() => { setShareYear(year); }, [year]);

  const create = async () => {
    setBusy(true);
    try {
      const { data } = await api.post('/accountant-shares', { year: shareYear, label: label.trim(), days });
      setCreated(data);
      setLabel('');
      load();
    } catch (err) {
      toast.error(err.response?.data?.message || 'Could not make that link.');
    } finally {
      setBusy(false);
    }
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(created.link);
      toast.success('Link copied.');
    } catch {
      toast.error('Select the link and copy it.');
    }
  };

  const turnOff = async (share) => {
    if (!window.confirm(`Turn off the link for ${share.label}? It stops working straight away.`)) return;
    try {
      await api.delete(`/accountant-shares/${share.id}`);
      if (created?.share?.id === share.id) setCreated(null);
      toast.success('Link turned off.');
      load();
    } catch {
      toast.error('Could not turn that link off. Try again.');
    }
  };

  const download = async () => {
    setDownloading(true);
    try {
      const res = await api.post('/exports/accountant-package', { year: shareYear }, { responseType: 'blob' });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement('a');
      a.href = url;
      a.download = `accountant-package-${shareYear}.xlsx`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      toast.error('Could not build the workbook.');
    } finally {
      setDownloading(false);
    }
  };

  const statusText = (s) => {
    if (s.status === 'revoked') return 'Turned off';
    if (s.status === 'expired') return 'Expired';
    return `Open until ${formatLongDate(s.expires_at.slice(0, 10))}`;
  };

  return (
    <Card style={{ marginTop: 12, padding: 0 }}>
      <div style={{ padding: '14px 20px', borderBottom: '1px solid var(--line2)' }}>
        <CardTitle>Your accountant</CardTitle>
        <p style={{ fontSize: 12.5, color: 'var(--sub)', margin: '5px 0 0', lineHeight: 1.55 }}>
          Send your accountant a private link to a year of your books: income, totals by line,
          every receipt, and what is still open. They do not need an account, and you can turn the
          link off at any time.
        </p>
      </div>

      <div style={{ padding: '14px 20px', display: 'grid', gap: 10 }}>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <input value={label} onChange={(e) => setLabel(e.target.value)} maxLength={120}
            placeholder="Who is it for? e.g. Priya, CPA" aria-label="Who the link is for"
            style={{ ...field, flex: '1 1 220px' }} />
          <select value={shareYear} onChange={(e) => setShareYear(Number(e.target.value))} aria-label="Tax year" style={field}>
            {[year, year - 1].map((y) => (
              <option key={y} value={y}>{yearLabel?.startsWith('FY') ? `FY ${y}-${String(y + 1).slice(-2)}` : y}</option>
            ))}
          </select>
          <select value={days} onChange={(e) => setDays(Number(e.target.value))} aria-label="How long the link works" style={field}>
            {DAY_CHOICES.map((d) => <option key={d} value={d}>{d} days</option>)}
          </select>
          <button type="button" onClick={create} disabled={busy || label.trim().length < 2}
            style={{ font: "700 12.5px 'Hanken Grotesk',system-ui,sans-serif", background: 'var(--acc)', color: 'var(--onAcc)', border: 'none', padding: '9px 14px', borderRadius: 8, cursor: busy || label.trim().length < 2 ? 'not-allowed' : 'pointer', opacity: busy || label.trim().length < 2 ? 0.55 : 1 }}>
            {busy ? 'Making…' : 'Make link'}
          </button>
        </div>
        <button type="button" onClick={download} disabled={downloading}
          style={{ justifySelf: 'start', font: "600 12.5px 'Hanken Grotesk',system-ui,sans-serif", background: 'none', border: 'none', color: 'var(--accTxt)', padding: 0, cursor: 'pointer' }}>
          {downloading ? 'Building the workbook…' : `Or download the ${shareYear} workbook yourself`}
        </button>

        {created && (
          <div style={{ background: 'var(--accSoft)', border: '1px solid var(--accBd)', borderRadius: 10, padding: '12px 14px', display: 'grid', gap: 8 }}>
            <div style={{ fontSize: 13, color: 'var(--txt)', fontWeight: 600 }}>
              Copy this link now. For your security it is shown only once.
            </div>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <input readOnly value={created.link} onFocus={(e) => e.target.select()} aria-label="Link for your accountant"
                style={{ ...field, flex: '1 1 260px', fontFamily: "'JetBrains Mono',monospace", fontSize: 12 }} />
              <button type="button" onClick={copy}
                style={{ font: "700 12.5px 'Hanken Grotesk',system-ui,sans-serif", background: 'var(--acc)', color: 'var(--onAcc)', border: 'none', padding: '8px 14px', borderRadius: 8, cursor: 'pointer' }}>
                Copy
              </button>
            </div>
            <div style={{ fontSize: 12, color: 'var(--sub)' }}>
              Anyone with it can see your {created.share.year} books until {formatLongDate(created.share.expires_at.slice(0, 10))}.
              Send it only to your accountant.
            </div>
          </div>
        )}
      </div>

      {shares.length > 0 && (
        <div style={{ borderTop: '1px solid var(--line2)' }}>
          {shares.map((s) => (
            <div key={s.id} style={{ padding: '11px 20px', borderBottom: '1px solid var(--line2)', display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap', opacity: s.status === 'active' ? 1 : 0.6 }}>
              <div style={{ flex: '1 1 220px', minWidth: 0 }}>
                <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--txt)' }}>{s.label} · {s.year}</div>
                <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 2 }}>
                  {statusText(s)} · opened {plural(s.opened, 'time')}
                  {s.visitors > 1 ? ` by ${s.visitors} different people` : ''}
                  {s.downloads ? ` · ${plural(s.downloads, 'download')}` : ''}
                  {s.last_viewed_at ? ` · last ${formatLongDate(s.last_viewed_at.slice(0, 10))}` : ''}
                </div>
              </div>
              {s.status === 'active' && (
                <button type="button" onClick={() => turnOff(s)}
                  style={{ font: "600 12px 'Hanken Grotesk',system-ui,sans-serif", background: 'transparent', color: 'var(--txt)', border: '1px solid var(--chipbd)', padding: '6px 12px', borderRadius: 8, cursor: 'pointer' }}>
                  Turn off
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}
