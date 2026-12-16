import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import api from '../services/api';
import { isAuthenticated, getUser } from '../utils/auth';
import { setActingBusiness } from '../utils/business';
import { syncUserFromServer } from '../utils/session';
import { useTheme } from '../contexts/ThemeContext';
import { cardBase } from '../components/console/styles';

/**
 * Accepting an invite into someone's books. zeno.example.com/join#<token>.
 *
 * The token stays in the fragment. Anyone can see who invited them and to
 * what; only an account signed in as the invited address can accept. If
 * the person is not signed in, the token waits in sessionStorage until they
 * are, and the console brings them back here.
 */

const KEY = 'zeno_join';

function readToken() {
  try {
    const fromHash = decodeURIComponent((window.location.hash || '').replace(/^#/, '')).trim();
    if (fromHash) {
      sessionStorage.setItem(KEY, fromHash);
      return fromHash;
    }
    return sessionStorage.getItem(KEY) || '';
  } catch {
    return '';
  }
}

const heading = { fontFamily: "'Bricolage Grotesque',system-ui,sans-serif", fontWeight: 700, color: 'var(--hd)', margin: 0 };
const sub = { fontSize: 13.5, color: 'var(--sub)', lineHeight: 1.55, margin: '8px 0 0' };
const btn = {
  display: 'inline-block', font: "700 13px 'Hanken Grotesk',system-ui,sans-serif", background: 'var(--acc)', color: 'var(--onAcc)',
  border: 'none', padding: '9px 14px', borderRadius: 9, cursor: 'pointer', textDecoration: 'none',
};

export default function Join() {
  const { isDark } = useTheme();
  const navigate = useNavigate();
  const [token] = useState(readToken);
  const [invite, setInvite] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const signedIn = isAuthenticated();
  const me = getUser();

  useEffect(() => {
    document.title = 'Join on Zeno';
    if (!token) { setError('This link is incomplete. Ask for it again.'); return; }
    api.get('/team/invite', { headers: { 'X-Join-Token': token } })
      .then(({ data }) => setInvite(data.invite))
      .catch((err) => setError(err.response?.data?.message || 'This invite link does not work. Ask for a new one.'));
  }, [token]);

  const accept = async () => {
    setBusy(true);
    try {
      const { data } = await api.post('/team/accept', { token });
      try { sessionStorage.removeItem(KEY); } catch { /* ignore */ }
      await syncUserFromServer();
      setActingBusiness(data.business_id);
      navigate('/dashboard');
      window.location.reload();
    } catch (err) {
      setError(err.response?.data?.message || 'Could not accept the invite.');
      setBusy(false);
    }
  };

  const wrongAccount = signedIn && invite && me?.email && me.email.toLowerCase() !== invite.email;

  return (
    <div className="zeno-console" data-theme={isDark ? 'dark' : 'light'} style={{ minHeight: '100vh', background: 'var(--bg)', padding: '48px 16px' }}>
      <section style={{ ...cardBase, maxWidth: 520, margin: '0 auto', padding: 24 }}>
        <h1 style={{ ...heading, fontSize: 20 }}>{invite ? `Join ${invite.business}` : 'Join a business on Zeno'}</h1>
        {error ? <p style={sub}>{error}</p> : !invite ? <p style={sub}>Loading…</p> : (
          <>
            <p style={sub}>
              {invite.invited_by} has invited <b>{invite.email}</b> to work in the books of {invite.business} as {invite.role === 'accountant' ? 'their accountant' : 'staff'}.
              {invite.role === 'accountant'
                ? ' You will see everything and can export it; you cannot change the books.'
                : ' You can upload receipts, send invoices and answer Zeno\'s questions; you will not see the bank, the tax estimate or billing.'}
            </p>
            <div style={{ marginTop: 18, display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
              {!signedIn ? (
                <>
                  <Link to="/login" style={btn}>Sign in as {invite.email}</Link>
                  <Link to="/signup" style={{ ...btn, background: 'transparent', color: 'var(--accTxt)', border: '1px solid var(--accBd)' }}>Create an account</Link>
                </>
              ) : wrongAccount ? (
                <p style={{ ...sub, margin: 0 }}>You are signed in as {me.email}. Sign out and sign in as {invite.email} to accept.</p>
              ) : (
                <button type="button" onClick={accept} disabled={busy} style={btn}>{busy ? 'Joining…' : 'Accept and open the books'}</button>
              )}
            </div>
          </>
        )}
      </section>
    </div>
  );
}
