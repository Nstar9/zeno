import { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';

import api from '../services/api';

/**
 * The people in a business's books.
 *
 * Staff put evidence in and answer Zeno's questions; an accountant reads
 * everything and changes nothing. Invites go to an email address and only
 * that address can accept. The link is shown once, when it is made, so the
 * owner can send it themselves if the email does not arrive.
 */

const field = {
  background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 8,
  padding: '8px 10px', color: 'var(--txt)', fontFamily: 'inherit', fontSize: 13,
};
const btn = {
  font: "700 13px 'Hanken Grotesk',system-ui,sans-serif", background: 'var(--acc)', color: 'var(--onAcc)',
  border: 'none', padding: '8px 14px', borderRadius: 9, cursor: 'pointer',
};
const ghost = { ...btn, background: 'transparent', color: 'var(--accTxt)', border: '1px solid var(--accBd)', fontWeight: 600 };

const ROLES = [
  { value: 'staff', label: 'Staff', hint: 'Uploads receipts, sends invoices, answers Zeno\'s questions. Does not see the bank, the tax estimate or billing.' },
  { value: 'accountant', label: 'Accountant', hint: 'Sees everything and can export it and record TDS. Changes nothing else.' },
];

export default function TeamCard() {
  const [members, setMembers] = useState([]);
  const [email, setEmail] = useState('');
  const [role, setRole] = useState('staff');
  const [made, setMade] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get('/team');
      setMembers(data.members || []);
    } catch {
      setMembers([]);
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const send = async () => {
    setBusy(true);
    try {
      const { data } = await api.post('/team/invites', { email: email.trim(), role });
      setMade(data);
      setEmail('');
      load();
    } catch (err) {
      toast.error(err.response?.data?.message || 'Could not send that invite.');
    } finally {
      setBusy(false);
    }
  };
  const remove = async (m) => {
    try {
      const { data } = await api.delete(`/team/members/${m.id}`);
      setMembers(data.members || []);
      toast.success(m.status === 'active' ? `${m.email} no longer has access.` : 'Invite withdrawn.');
    } catch (err) {
      toast.error(err.response?.data?.message || 'Could not remove them.');
    }
  };
  const copy = async (text) => {
    try { await navigator.clipboard.writeText(text); toast.success('Copied.'); } catch { /* shown on screen */ }
  };

  return (
    <div style={{ padding: '14px 20px', display: 'grid', gap: 12 }}>
      <p style={{ fontSize: 12.5, color: 'var(--sub)', margin: 0, lineHeight: 1.55 }}>
        Let someone upload receipts, send invoices and answer Zeno's questions — or give your accountant a read-only seat. They sign in as themselves; every change they make is on the record under their own name.
      </p>
      {members.length > 0 && (
        <div style={{ display: 'grid', gap: 6 }}>
          {members.map((m) => (
            <div key={m.id} style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', fontSize: 13, color: 'var(--txt)', padding: '8px 0', borderTop: '1px solid var(--line2)' }}>
              <span style={{ flex: 1, minWidth: 180 }}>
                <span style={{ fontWeight: 600 }}>{m.name || m.email}</span>{m.name ? <span style={{ color: 'var(--sub)' }}> · {m.email}</span> : null}
              </span>
              <span style={{ font: "600 10px 'JetBrains Mono',monospace", letterSpacing: '.06em', textTransform: 'uppercase', color: m.status === 'active' ? 'var(--accTxt)' : 'var(--mut)' }}>
                {m.role} · {m.status === 'active' ? 'active' : 'invited'}
              </span>
              <button type="button" onClick={() => remove(m)} style={{ ...ghost, padding: '4px 9px', fontSize: 12 }}>{m.status === 'active' ? 'Remove' : 'Withdraw'}</button>
            </div>
          ))}
        </div>
      )}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        <input type="email" placeholder="name@company.com" value={email} onChange={(e) => setEmail(e.target.value)} style={{ ...field, flex: 1, minWidth: 200 }} />
        <select value={role} onChange={(e) => setRole(e.target.value)} style={field}>
          {ROLES.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
        </select>
        <button type="button" onClick={send} disabled={busy || !email.trim()} style={{ ...btn, opacity: busy || !email.trim() ? 0.6 : 1 }}>Invite</button>
      </div>
      <p style={{ fontSize: 12, color: 'var(--mut)', margin: 0, lineHeight: 1.5 }}>{ROLES.find((r) => r.value === role)?.hint}</p>
      {made && (
        <div style={{ background: 'rgba(31,157,107,.08)', border: '1px solid rgba(31,157,107,.3)', borderRadius: 10, padding: '12px 14px' }}>
          <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--txt)' }}>Invite made for {made.member.email}. Send them this link if the email does not arrive — it is shown only now.</div>
          <div style={{ display: 'flex', gap: 8, marginTop: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            <code style={{ ...field, flex: 1, minWidth: 240, wordBreak: 'break-all', fontSize: 12, fontFamily: "'JetBrains Mono',monospace" }}>{made.link}</code>
            <button type="button" onClick={() => copy(made.link)} style={btn}>Copy</button>
          </div>
          <div style={{ fontSize: 12, color: 'var(--mut)', marginTop: 6 }}>Only an account signed in as {made.member.email} can accept it. It works for 14 days.</div>
        </div>
      )}
    </div>
  );
}
