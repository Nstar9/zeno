import { useState } from 'react';
import toast from 'react-hot-toast';

import { getUser } from '../utils/auth';
import { PageHeader, Card, PrimaryButton, Icon, ScreenWrap } from '../components/console/ui';
import { cardBase } from '../components/console/styles';
import { ICONS } from '../constants/consoleIcons';

const ROLES = ['Admin', 'Member', 'Accountant'];
const ROLE_HINTS = {
  Admin: 'Admins manage members, budgets, and bank connections.',
  Member: 'Members upload receipts and see their own expenses.',
  Accountant: 'Accountants get read-only access to everything — perfect for tax season.',
};

export default function Invite() {
  const user = getUser();
  const [email, setEmail] = useState('');
  const [role, setRole] = useState('Member');
  const [copied, setCopied] = useState(false);

  const firstName = ((user?.full_name || user?.name || 'You').trim().split(' ')[0]) || 'You';
  const ownerEmail = user?.email || 'you@zeno.example.com';
  const inviteLink = `${window.location.origin}/signup?ref=${user?.id || 'team'}`;

  const copyLink = () => {
    navigator.clipboard.writeText(inviteLink);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const sendInvite = () => {
    const to = email.trim();
    if (!to) { toast.error('Enter an email to invite'); return; }
    const subject = encodeURIComponent('Join me on Zeno');
    const body = encodeURIComponent(`Hi — I'd like you to join my Zeno workspace as a ${role}. Sign up here: ${inviteLink}`);
    window.location.href = `mailto:${to}?subject=${subject}&body=${body}`;
    toast.success(`Invite drafted for ${to}`);
  };

  const members = [
    { initial: firstName[0]?.toUpperCase() || 'Y', name: firstName, email: ownerEmail, role: 'Owner', avatarBg: 'linear-gradient(145deg,#16B8A6,#0E8C80)', roleFg: 'var(--accTxt)', roleBg: 'var(--accSoft)', roleBd: 'var(--accBd)' },
  ];

  const seg = (r) => ({ font: "600 11.5px 'Hanken Grotesk',sans-serif", color: role === r ? 'var(--onAcc)' : 'var(--sub)', background: role === r ? 'var(--accD)' : 'transparent', border: 'none', padding: '7px 13px', borderRadius: 8, cursor: 'pointer', fontFamily: 'inherit' });

  return (
    <ScreenWrap width={760}>
      <PageHeader title="Invite your team" subtitle="Your accountant sees everything read-only. Teammates can add receipts of their own." />

      <Card style={{ padding: 20, marginTop: 22 }}>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="colleague@company.com" className="zc-focusbd" style={{ flex: 1, minWidth: 180, background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 10, padding: '11px 14px', fontFamily: 'inherit', fontSize: 13.5, color: 'var(--txt)', outline: 'none' }} />
          <div style={{ display: 'inline-flex', background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 10, padding: 3, gap: 2, flexShrink: 0 }}>
            {ROLES.map((r) => <button key={r} type="button" onClick={() => setRole(r)} style={seg(r)}>{r}</button>)}
          </div>
          <PrimaryButton onClick={sendInvite} style={{ padding: '11px 18px', fontSize: 13 }}>Send invite</PrimaryButton>
        </div>
        <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 12 }}>{ROLE_HINTS[role]}</div>
      </Card>

      <div style={{ ...cardBase, marginTop: 14, overflow: 'hidden' }}>
        <div style={{ padding: '14px 20px', borderBottom: '1px solid var(--line)', fontWeight: 700, fontSize: 14, color: 'var(--txt)' }}>Members</div>
        {members.map((m) => (
          <div key={m.email} style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '12px 20px', borderBottom: '1px solid var(--line2)' }}>
            <span style={{ width: 30, height: 30, borderRadius: 9, background: m.avatarBg, display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 700, fontSize: 12, color: '#fff', flexShrink: 0 }}>{m.initial}</span>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--txt)' }}>{m.name}</div>
              <div style={{ font: "500 10.5px 'JetBrains Mono',monospace", color: 'var(--mut)', marginTop: 2 }}>{m.email}</div>
            </div>
            <span style={{ font: "600 10px 'JetBrains Mono',monospace", color: m.roleFg, background: m.roleBg, border: `1px solid ${m.roleBd}`, padding: '3px 9px', borderRadius: 6, textTransform: 'uppercase', letterSpacing: '.08em' }}>{m.role}</span>
          </div>
        ))}
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 12, background: 'var(--accSoft)', border: '1px solid var(--accBd)', borderRadius: 12, padding: '13px 16px', marginTop: 14 }}>
        <Icon path={ICONS.link} size={16} stroke="var(--accTxt)" />
        <div style={{ flex: 1, fontSize: 12.5, color: 'var(--b2)' }}>Or share a join link — anyone with it joins as a <b style={{ color: 'var(--txt)' }}>Member</b>.</div>
        <button type="button" onClick={copyLink} style={{ fontWeight: 600, fontSize: 12, color: 'var(--accTxt)', border: '1px solid var(--accBd)', background: 'transparent', padding: '6px 12px', borderRadius: 8, cursor: 'pointer', whiteSpace: 'nowrap', fontFamily: 'inherit' }}>{copied ? 'Copied!' : 'Copy link'}</button>
      </div>
    </ScreenWrap>
  );
}
