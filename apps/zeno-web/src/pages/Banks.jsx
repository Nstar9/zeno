import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { usePlaidLink } from 'react-plaid-link';

import { bankAPI, receiptAPI } from '../services/api';
import { usePreferences } from '../contexts/PreferencesContext';
import { formatCurrency as formatCurrencyUtil, formatLongDate } from '../utils/formatters';
import { PageHeader, Card, CardTitle, Icon, PrimaryButton, GhostButton, ScreenWrap } from '../components/console/ui';
import { cardBase } from '../components/console/styles';
import { ICONS } from '../constants/consoleIcons';

export default function Banks() {
  const { preferences } = usePreferences();
  const fmt = (a) => formatCurrencyUtil(a, preferences.currency);

  const [connections, setConnections] = useState([]);
  const [unmatched, setUnmatched] = useState([]);
  const [subscriptions, setSubscriptions] = useState([]);
  const [linkToken, setLinkToken] = useState(null);
  const [configured, setConfigured] = useState(true);
  const [aa, setAa] = useState(false);          // India: connect through the Account Aggregator
  const [mobile, setMobile] = useState('');
  const [aaBusy, setAaBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);

  const [matchingTxn, setMatchingTxn] = useState(null);
  const [receipts, setReceipts] = useState([]);
  const [receiptSearch, setReceiptSearch] = useState('');

  const fetchData = useCallback(async () => {
    try {
      const [connectionsRes, txnsRes, subsRes] = await Promise.all([
        bankAPI.connections(),
        bankAPI.transactions('unmatched', 100),
        bankAPI.subscriptions().catch(() => null),
      ]);
      setConnections(connectionsRes.data?.connections || []);
      setUnmatched(txnsRes.data?.transactions || []);
      setSubscriptions(subsRes?.data?.subscriptions || []);
    } catch (error) {
      console.error('Error loading bank data:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { fetchData(); }, [fetchData]);

  useEffect(() => {
    bankAPI.linkToken()
      .then((res) => {
        if (res.data?.kind === 'link_token') setLinkToken(res.data.link_token);
        // A country served by an Account Aggregator gets a consent flow, not
        // a widget; the mobile number is asked for first.
        if (res.data?.provider === 'setu_aa' || res.data?.kind === 'redirect') setAa(true);
      })
      .catch((error) => { if (error.response?.status === 503) setConfigured(false); });
  }, []);

  // Back from the Account Aggregator's approval page: finish the connection.
  useEffect(() => {
    let consentId = null;
    try { consentId = sessionStorage.getItem('zeno_aa_consent'); } catch { /* private mode */ }
    if (!consentId) return;
    const toastId = toast.loading('Checking your approval…');
    bankAPI.completeConsent(consentId)
      .then((res) => {
        try { sessionStorage.removeItem('zeno_aa_consent'); } catch { /* ignore */ }
        toast.success(`Connected. Pulled ${res.data?.transactions_added ?? 0} transactions.`, { id: toastId, duration: 6000 });
        fetchData();
      })
      .catch((error) => {
        toast.error(error.response?.data?.message || 'The bank is not connected yet.', { id: toastId, duration: 8000 });
      });
  }, [fetchData]);

  const startConsent = async () => {
    setAaBusy(true);
    try {
      const res = await bankAPI.linkToken({ provider: 'setu_aa', mobile, redirect_url: `${window.location.origin}/banks` });
      if (res.data?.kind === 'redirect' && res.data.value) {
        try { sessionStorage.setItem('zeno_aa_consent', res.data.consent_id); } catch { /* ignore */ }
        window.location.assign(res.data.value);
        return;
      }
      toast.error('Could not start the bank connection.');
    } catch (error) {
      toast.error(error.response?.data?.message || 'Could not start the bank connection.');
    } finally {
      setAaBusy(false);
    }
  };

  const onPlaidSuccess = useCallback(async (publicToken, metadata) => {
    const toastId = toast.loading('Connecting your bank…');
    try {
      const res = await bankAPI.exchange(publicToken, metadata?.institution?.name);
      const { transactions_added: added = 0, unmatched: unmatchedCount = 0 } = res.data || {};
      toast.success(
        added > 0
          ? `Connected! Pulled ${added} transactions — ${unmatchedCount} have no receipt yet.`
          : 'Connected! First transactions can take a minute — hit Sync shortly.',
        { id: toastId, duration: 6000 },
      );
      fetchData();
    } catch (error) {
      toast.error(error.response?.data?.error || 'Connection failed. Please try again.', { id: toastId });
    }
  }, [fetchData]);

  const { open: openPlaid, ready: plaidReady } = usePlaidLink({ token: linkToken, onSuccess: onPlaidSuccess });

  const handleSync = async () => {
    setSyncing(true);
    const toastId = toast.loading('Syncing transactions…');
    try {
      const res = await bankAPI.sync();
      const { transactions_added: added = 0, matched = 0 } = res.data || {};
      toast.success(`Synced ${added} new transactions, auto-matched ${matched}.`, { id: toastId });
      fetchData();
    } catch (error) {
      toast.error(error.response?.data?.error || 'Sync failed', { id: toastId });
    } finally {
      setSyncing(false);
    }
  };

  const handleDisconnect = async (connection) => {
    if (!window.confirm(`Disconnect ${connection.institution_name || 'this bank'}? Its imported transactions will be removed.`)) return;
    try {
      await bankAPI.disconnect(connection.id);
      toast.success('Bank disconnected');
      fetchData();
    } catch { toast.error('Failed to disconnect'); }
  };

  const handleDismiss = async (txn) => {
    try {
      await bankAPI.dismiss(txn.id);
      setUnmatched((prev) => prev.filter((t) => t.id !== txn.id));
      toast.success('Charge dismissed — no receipt needed');
    } catch { toast.error('Failed to dismiss'); }
  };

  const openMatchModal = async (txn) => {
    setMatchingTxn(txn);
    setReceiptSearch('');
    try {
      const res = await receiptAPI.getAll({ limit: 100 });
      setReceipts(res.data?.receipts || []);
    } catch { setReceipts([]); }
  };

  const handleMatch = async (receipt) => {
    try {
      await bankAPI.match(matchingTxn.id, receipt.id);
      setUnmatched((prev) => prev.filter((t) => t.id !== matchingTxn.id));
      setMatchingTxn(null);
      toast.success(`Matched to ${receipt.vendor_name}`);
    } catch { toast.error('Failed to match'); }
  };

  const filteredReceipts = receipts.filter((r) => (r.vendor_name || '').toLowerCase().includes(receiptSearch.toLowerCase()));

  return (
    <ScreenWrap>
      <PageHeader
        title="Banks"
        subtitle="Zeno cross-checks every charge against your receipts — nothing slips through."
        right={
          <div style={{ display: 'flex', gap: 8 }}>
            {connections.length > 0 && (
              <GhostButton onClick={handleSync} style={{ opacity: syncing ? 0.6 : 1 }}>
                <Icon path={ICONS.sync} size={13} width={2} />Sync now
              </GhostButton>
            )}
            {!aa && (
              <PrimaryButton onClick={() => openPlaid()} style={{ opacity: !plaidReady || !configured ? 0.6 : 1 }}>
                <Icon path={ICONS.plus} size={13} width={2.4} />Connect bank
              </PrimaryButton>
            )}
          </div>
        }
      />

      {aa && (
        <div style={{ ...cardBase, padding: '14px 16px', marginTop: 18, display: 'grid', gap: 8 }}>
          <div style={{ fontWeight: 700, fontSize: 14, color: 'var(--txt)' }}>Connect your bank through the Account Aggregator</div>
          <div style={{ fontSize: 12.5, color: 'var(--sub)', lineHeight: 1.55 }}>
            India's banks share statements only through the RBI's Account Aggregator framework. Enter the mobile number your bank accounts are registered with; you approve exactly what Zeno may read, and for how long, on the aggregator's own page. Zeno fetches once a day.
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <input value={mobile} onChange={(e) => setMobile(e.target.value)} placeholder="10-digit mobile number" inputMode="numeric" maxLength={14}
              style={{ background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 8, padding: '8px 10px', color: 'var(--txt)', fontFamily: "'JetBrains Mono',monospace", fontSize: 13, minWidth: 200 }} />
            <PrimaryButton onClick={startConsent} style={{ opacity: aaBusy || mobile.replace(/\D/g, '').length < 10 ? 0.6 : 1 }}>
              {aaBusy ? 'Starting…' : 'Approve on the aggregator'}
            </PrimaryButton>
          </div>
        </div>
      )}

      {!configured && (
        <div style={{ ...cardBase, borderColor: 'rgba(240,168,97,.35)', background: 'rgba(240,168,97,.06)', padding: '13px 16px', marginTop: 18, display: 'flex', alignItems: 'center', gap: 10, color: 'var(--warn)', fontSize: 13 }}>
          Bank connections aren&apos;t configured on this server yet (missing Plaid credentials).
        </div>
      )}

      <div className="zc-2col" style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) minmax(0,1.4fr)', gap: 14, marginTop: 22, alignItems: 'start' }}>
        {/* left column */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          {connections.length === 0 ? (
            <Card style={{ padding: '16px 18px' }}>
              <div style={{ fontSize: 13, color: 'var(--sub)' }}>No banks connected yet. Connect one and Zeno cross-checks every charge against your receipts.</div>
            </Card>
          ) : connections.map((c) => (
            <div key={c.id} style={{ ...cardBase, padding: '16px 18px', minWidth: 0, display: 'flex', alignItems: 'center', gap: 13 }}>
              <span style={{ width: 38, height: 38, borderRadius: 11, background: 'linear-gradient(145deg,#16B8A6,#0E8C80)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                <Icon path={ICONS.bank} size={18} stroke="#fff" />
              </span>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontWeight: 700, fontSize: 14, color: 'var(--txt)' }}>{c.institution_name || 'Bank account'}</div>
                <div style={{ font: "500 10.5px 'JetBrains Mono',monospace", color: 'var(--mut)', marginTop: 3, textTransform: 'uppercase' }}>
                  Last synced · {c.last_synced_at ? formatLongDate(c.last_synced_at) : 'never'}
                </div>
              </div>
              {c.status === 'consent_expired' && (
                <span style={{ font: "600 10px 'JetBrains Mono',monospace", color: 'var(--warn)' }}>CONSENT EXPIRED — connect again</span>
              )}
              {c.status === 'active' && (
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, font: "600 10px 'JetBrains Mono',monospace", color: 'var(--accTxt)' }}>
                  <span className="zc-blink" style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--acc)' }} />LIVE
                </span>
              )}
              <button type="button" onClick={() => handleDisconnect(c)} title="Disconnect" style={{ background: 'none', border: 'none', color: 'var(--mut)', cursor: 'pointer', padding: 4, display: 'flex' }}>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14" /></svg>
              </button>
            </div>
          ))}

          {subscriptions.length > 0 && (
            <Card>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
                <CardTitle>Recurring charges</CardTitle>
                <span style={{ font: "600 10px 'JetBrains Mono',monospace", color: 'var(--mut)' }}>{subscriptions.length} DETECTED</span>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', marginTop: 8 }}>
                {subscriptions.map((s) => (
                  <div key={`${s.merchant}-${s.amount}`} style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '9px 0', borderBottom: '1px solid var(--line2)' }}>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ fontWeight: 600, fontSize: 12.5, color: 'var(--txt)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{s.merchant}</div>
                      <div style={{ font: "500 10px 'JetBrains Mono',monospace", color: 'var(--mut)', marginTop: 2, textTransform: 'uppercase' }}>{fmt(s.amount)}/{s.cadence.slice(0, 2)} · {formatLongDate(s.last_charged)}</div>
                    </div>
                    <span style={{ font: "600 11.5px 'JetBrains Mono',monospace", color: 'var(--b2)' }}>≈{fmt(s.estimated_yearly)}/yr</span>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>

        {/* unmatched queue */}
        <div style={{ background: 'rgba(242,97,107,.04)', border: '1px solid rgba(242,97,107,.2)', borderRadius: 14, padding: '18px 20px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 9 }}>
            <CardTitle>Charges with no receipt</CardTitle>
            {unmatched.length > 0 && <span style={{ font: "700 10.5px 'JetBrains Mono',monospace", background: 'rgba(242,97,107,.15)', color: '#F2616B', border: '1px solid rgba(242,97,107,.3)', padding: '2px 8px', borderRadius: 6 }}>{unmatched.length}</span>}
          </div>
          <p style={{ fontSize: 12.5, color: 'var(--redSub)', margin: '7px 0 0' }}>Each one you match or dismiss tightens your deduction estimate.</p>
          <div style={{ display: 'flex', flexDirection: 'column', marginTop: 10 }}>
            {loading && <div style={{ fontSize: 13, color: 'var(--sub)', padding: '8px 0' }}>Loading…</div>}
            {!loading && unmatched.length === 0 && <div style={{ fontSize: 13, color: 'var(--sub)', padding: '8px 0' }}>{connections.length === 0 ? 'Connect a bank to start catching missing receipts.' : 'All caught up — every charge is matched or dismissed.'}</div>}
            {unmatched.map((u) => (
              <div key={u.id} style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '10px 0', borderBottom: '1px solid var(--line2)' }}>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--txt)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{u.merchant_name || u.name}</div>
                  <div style={{ font: "500 10px 'JetBrains Mono',monospace", color: 'var(--mut)', marginTop: 2 }}>{formatLongDate(u.date)}{u.pending ? ' · pending' : ''}</div>
                </div>
                <span style={{ font: "600 13px 'JetBrains Mono',monospace", color: 'var(--txt)', whiteSpace: 'nowrap' }}>{fmt(u.amount)}</span>
                <button type="button" onClick={() => openMatchModal(u)} style={{ fontWeight: 600, fontSize: 11.5, color: 'var(--accTxt)', border: '1px solid var(--accBd)', background: 'var(--accSoft)', padding: '5px 10px', borderRadius: 7, cursor: 'pointer', whiteSpace: 'nowrap', flexShrink: 0, fontFamily: 'inherit' }}>Match</button>
                <button type="button" onClick={() => handleDismiss(u)} style={{ fontWeight: 600, fontSize: 11.5, color: 'var(--sub)', border: '1px solid var(--chipbd)', background: 'transparent', padding: '5px 10px', borderRadius: 7, cursor: 'pointer', whiteSpace: 'nowrap', flexShrink: 0, fontFamily: 'inherit' }}>Dismiss</button>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* match modal */}
      {matchingTxn && (
        <div onClick={() => setMatchingTxn(null)} style={{ position: 'fixed', inset: 0, zIndex: 80, background: 'rgba(0,0,0,.5)', backdropFilter: 'blur(4px)', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 16 }}>
          <div className="zeno-console" data-theme={document.querySelector('.zeno-console')?.getAttribute('data-theme') || 'dark'} onClick={(e) => e.stopPropagation()} style={{ ...cardBase, background: 'var(--panel)', width: '100%', maxWidth: 520, maxHeight: '80vh', display: 'flex', flexDirection: 'column' }}>
            <div style={{ padding: 16, borderBottom: '1px solid var(--line)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div>
                <div style={{ fontWeight: 700, fontSize: 15, color: 'var(--txt)' }}>Match a receipt</div>
                <div style={{ fontSize: 12.5, color: 'var(--sub)', marginTop: 2 }}>{matchingTxn.merchant_name || matchingTxn.name} · {fmt(matchingTxn.amount)} · {formatLongDate(matchingTxn.date)}</div>
              </div>
              <button type="button" onClick={() => setMatchingTxn(null)} style={{ background: 'none', border: 'none', color: 'var(--mut)', cursor: 'pointer', padding: 4 }}>
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M18 6L6 18M6 6l12 12" /></svg>
              </button>
            </div>
            <div style={{ padding: 14, borderBottom: '1px solid var(--line)', position: 'relative' }}>
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="var(--mut)" strokeWidth="2" strokeLinecap="round" style={{ position: 'absolute', left: 24, top: '50%', transform: 'translateY(-50%)' }}><circle cx="11" cy="11" r="7" /><path d="M20 20l-3.5-3.5" /></svg>
              <input autoFocus type="text" placeholder="Search receipts by vendor…" value={receiptSearch} onChange={(e) => setReceiptSearch(e.target.value)} className="zc-focusbd" style={{ width: '100%', background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 9, padding: '9px 12px 9px 34px', fontFamily: 'inherit', fontSize: 13, color: 'var(--txt)', outline: 'none' }} />
            </div>
            <div style={{ overflowY: 'auto' }}>
              {filteredReceipts.length === 0 ? (
                <div style={{ padding: 24, textAlign: 'center', fontSize: 13, color: 'var(--sub)' }}>No receipts found. <Link to="/expenses" style={{ color: 'var(--accTxt)', fontWeight: 600 }}>Upload one</Link></div>
              ) : filteredReceipts.map((r) => (
                <button key={r.id} type="button" onClick={() => handleMatch(r)} className="zc-row" style={{ width: '100%', padding: 14, display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, background: 'transparent', border: 'none', borderBottom: '1px solid var(--line2)', cursor: 'pointer', textAlign: 'left', fontFamily: 'inherit' }}>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontWeight: 600, fontSize: 13.5, color: 'var(--txt)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{r.vendor_name}</div>
                    <div style={{ fontSize: 12, color: 'var(--sub)' }}>{r.transaction_date ? formatLongDate(r.transaction_date) : '—'} · {r.category}</div>
                  </div>
                  <span style={{ font: "600 13px 'JetBrains Mono',monospace", color: 'var(--txt)', flexShrink: 0 }}>{fmt(r.amount)}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </ScreenWrap>
  );
}
