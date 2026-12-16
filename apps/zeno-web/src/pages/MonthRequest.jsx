import { useCallback, useEffect, useState } from 'react';

import api from '../services/api';
import { useTheme } from '../contexts/ThemeContext';
import RequestList from '../components/close/RequestList';
import { cardBase } from '../components/console/styles';

/**
 * A month's questions, answered from the link in a message. No sign-in.
 *
 * The link is zeno.example.com/request#<token>. The token lives in the fragment,
 * which the browser never sends to a server, and this page passes it to the
 * API in a header -- so it never lands in a CDN log, a request log, analytics
 * or a Referer. The page also asks not to be indexed and to send no referrer.
 */

const TOKEN_HEADER = 'X-Request-Token';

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
    document.title = 'Your month | Zeno';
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

const heading = { fontFamily: "'Bricolage Grotesque',system-ui,sans-serif", fontWeight: 700, fontSize: 26, color: 'var(--hd)', margin: 0, letterSpacing: '-.01em' };
const lead = { fontSize: 15.5, color: 'var(--b2)', margin: '8px 0 0', lineHeight: 1.55 };
const small = { fontSize: 12.5, color: 'var(--mut)', lineHeight: 1.6, margin: 0 };

function Notice({ title, body, onRetry }) {
  return (
    <div>
      <h1 style={heading}>{title}</h1>
      <p style={lead}>{body}</p>
      <div style={{ display: 'flex', gap: 10, marginTop: 20, flexWrap: 'wrap' }}>
        {onRetry && (
          <button type="button" onClick={onRetry}
            style={{ font: "700 14px 'Hanken Grotesk',system-ui,sans-serif", background: 'var(--acc)', color: 'var(--onAcc)', border: 'none', padding: '11px 18px', borderRadius: 10, cursor: 'pointer' }}>
            Try again
          </button>
        )}
        <a href="/login" style={{ font: "600 14px 'Hanken Grotesk',system-ui,sans-serif", color: 'var(--accTxt)', padding: '11px 4px', textDecoration: 'none' }}>
          Sign in to Zeno
        </a>
      </div>
    </div>
  );
}

function Progress({ done, total }) {
  const pct = total ? Math.round((done / total) * 100) : 0;
  return (
    <div style={{ marginTop: 18 }}>
      <div role="progressbar" aria-valuemin={0} aria-valuemax={total} aria-valuenow={done}
        style={{ height: 6, borderRadius: 4, background: 'var(--chip)', overflow: 'hidden' }}>
        <div style={{ width: `${pct}%`, height: '100%', background: 'var(--acc)', transition: 'width .3s ease' }} />
      </div>
      <p style={{ ...small, marginTop: 7 }}>{done} of {total} done</p>
    </div>
  );
}

export default function MonthRequest() {
  usePrivatePage();
  const { isDark } = useTheme();
  const [token] = useState(readToken);
  const [data, setData] = useState(null);
  const [state, setState] = useState('loading'); // loading | ready | missing | gone | error
  const [message, setMessage] = useState('');
  const [stopping, setStopping] = useState(false);

  const headers = { [TOKEN_HEADER]: token };

  const fail = (err) => {
    const status = err.response?.status;
    setMessage(err.response?.data?.message || '');
    if (status === 404) setState('missing');
    else if (status === 410) setState('gone');
    else return false;
    return true;
  };

  const load = useCallback(async () => {
    if (!token) { setState('missing'); return; }
    setState('loading');
    try {
      const { data: view } = await api.get('/requests/view', { headers: { [TOKEN_HEADER]: token } });
      setData(view);
      setState('ready');
    } catch (err) {
      if (!fail(err)) setState('error');
    }
  }, [token]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { load(); }, [load]);

  const onAnswer = async (itemId, body) => {
    try {
      const { data: view } = await api.post(`/requests/items/${itemId}/answer`, body, { headers });
      setData(view);
    } catch (err) {
      if (!fail(err)) throw err;
    }
  };

  const onUpload = async (itemId, file) => {
    const form = new FormData();
    form.append('file', file);
    try {
      const { data: view } = await api.post(`/requests/items/${itemId}/evidence`, form, {
        headers: { ...headers, 'Content-Type': 'multipart/form-data' },
      });
      setData(view);
    } catch (err) {
      if (!fail(err)) throw err;
    }
  };

  const stop = async () => {
    if (!window.confirm(`Stop reminders for ${data.month}? You can still answer here any time.`)) return;
    setStopping(true);
    try {
      const { data: view } = await api.post('/requests/stop', {}, { headers });
      setData(view);
    } catch (err) {
      fail(err);
    } finally {
      setStopping(false);
    }
  };

  const open = data?.counts?.open || 0;
  const total = data?.items?.length || 0;
  const closed = data?.status === 'closed';

  return (
    <div className="zeno-console" data-theme={isDark ? 'dark' : 'light'} style={{ minHeight: '100vh' }}>
      <main style={{ maxWidth: 640, margin: '0 auto', padding: '28px 16px 64px' }}>
        <p style={{ font: "600 12px 'JetBrains Mono',monospace", letterSpacing: '.16em', color: 'var(--accTxt)', margin: '0 0 24px' }}>ZENO</p>

        {state === 'loading' && <p style={lead}>Loading your list…</p>}

        {state === 'missing' && (
          <Notice title="This link does not work"
            body="Use the most recent message from Zeno, or sign in to see what your books need." />
        )}

        {state === 'gone' && (
          <Notice title="This link has ended"
            body={message || 'Sign in to Zeno to see what is still needed.'} />
        )}

        {state === 'error' && (
          <Notice title="Something went wrong"
            body="Zeno could not load your list just now. Nothing you already sent was lost."
            onRetry={load} />
        )}

        {state === 'ready' && data && (
          <>
            <h1 style={heading}>{data.first_name ? `Hi ${data.first_name}.` : 'Hi.'}</h1>
            <p style={lead}>
              {closed
                ? `${data.month} is closed. Nothing more is needed.`
                : open
                  ? `Your reviewer needs ${open === 1 ? 'one thing' : `${open} things`} from you to close ${data.month}.`
                  : `That's everything for ${data.month}. Your reviewer takes it from here.`}
            </p>

            {!closed && total > 0 && <Progress done={total - open} total={total} />}

            {!closed && total > 0 && (
              <div style={{ ...cardBase, marginTop: 18, overflow: 'hidden' }}>
                <RequestList items={data.items} onAnswer={onAnswer} onUpload={onUpload} />
              </div>
            )}

            <footer style={{ marginTop: 26, display: 'grid', gap: 10 }}>
              {!closed && (data.reminders_stopped ? (
                <p style={small}>Reminders are off for {data.month}. You can still answer here.</p>
              ) : (
                <button type="button" onClick={stop} disabled={stopping}
                  style={{ justifySelf: 'start', font: "600 12.5px 'Hanken Grotesk',system-ui,sans-serif", background: 'none', border: 'none', color: 'var(--sub)', padding: 0, cursor: 'pointer', textDecoration: 'underline' }}>
                  {stopping ? 'Stopping…' : `Stop reminders for ${data.month}`}
                </button>
              ))}
              <p style={small}>
                This page shows only these items for {data.month}. Please do not forward the link.
              </p>
            </footer>
          </>
        )}
      </main>
    </div>
  );
}
