import { useState, useEffect } from 'react';
import { Outlet, NavLink, useNavigate, Link } from 'react-router-dom';
import { logout } from '../utils/auth';
import { useCurrentUser, userFirstName, userEmail } from '../hooks/useCurrentUser';
import UserAvatar from './UserAvatar';
import { useTheme } from '../contexts/ThemeContext';
import { ICONS, iconSvgProps } from '../constants/consoleIcons';
import api, { bankAPI, accountAPI } from '../services/api';
import { getActingBusiness, setActingBusiness, setActingCurrency } from '../utils/business';

const Icon = ({ path, size = 16, stroke = 'currentColor', width }) => (
  <svg width={size} height={size} {...iconSvgProps} stroke={stroke} strokeWidth={width || iconSvgProps.strokeWidth}>
    <path d={path} />
  </svg>
);

const NAV = [
  { to: '/dashboard', label: 'Dashboard', icon: ICONS.dash },
  { to: '/expenses', label: 'Expenses', icon: ICONS.exp },
  { to: '/analytics', label: 'Analytics', icon: ICONS.ana },
  { to: '/budget', label: 'Budgets', icon: ICONS.bud },
  { to: '/goals', label: 'Goals', icon: ICONS.goal },
  { to: '/banks', label: 'Banks', icon: ICONS.bank, badgeKey: 'unmatched' },
  { to: '/invoices', label: 'Invoices', icon: ICONS.invoice },
  { to: '/tax', label: 'Tax', icon: ICONS.tax },
  { to: '/books', label: 'Books', icon: ICONS.books },
  { to: '/ask', label: 'Ask Zeno', icon: ICONS.ask },
];

const NAV2 = [
  { to: '/pricing', label: 'Pricing', icon: ICONS.price, marketing: true },
  { to: '/settings#people', label: 'People in your books', icon: ICONS.invite },
  { to: '/settings', label: 'Settings', icon: ICONS.set },
  { to: '/help', label: 'Help', icon: ICONS.help },
];

// What each role sees. The server enforces the same; this keeps a staff
// member from landing on pages that would only answer 403.
const ROLE_NAV = {
  staff: new Set(['/dashboard', '/expenses', '/invoices', '/books', '/help']),
  accountant: new Set(['/dashboard', '/expenses', '/analytics', '/banks', '/invoices', '/tax', '/books', '/help']),
};

function BusinessSwitcher({ user, memberships, navigate }) {
  if (!memberships.length || !user) return null;
  const acting = getActingBusiness() || user.id;
  const change = (value) => {
    setActingBusiness(value === user.id ? null : value);
    navigate('/dashboard');
    window.location.reload();
  };
  return (
    <label style={{ display: 'grid', gap: 5, padding: '12px 8px 0' }}>
      <span style={{ font: "600 9px 'JetBrains Mono',monospace", letterSpacing: '.16em', color: 'var(--mut)', textTransform: 'uppercase' }}>Acting in</span>
      <select value={acting} onChange={(e) => change(e.target.value)}
        style={{ background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 8, padding: '7px 8px', color: 'var(--txt)', font: "600 12.5px 'Hanken Grotesk',system-ui,sans-serif" }}>
        <option value={user.id}>My own books</option>
        {memberships.map((m) => <option key={m.business_id} value={m.business_id}>{m.business} · {m.role}</option>)}
      </select>
    </label>
  );
}

function ZenoMark({ size = 32, radius = 9, svg = 18 }) {
  return (
    <span style={{ width: size, height: size, borderRadius: radius, background: 'linear-gradient(145deg,#16B8A6,#0E8C80)', boxShadow: '0 6px 16px -6px rgba(14,140,128,.8)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
      <svg width={svg} height={svg} viewBox="0 0 56 56" fill="none" stroke="#fff" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round"><path d="M17 21 H39" /><path d="M19 31 l6 6 l13 -14" /></svg>
    </span>
  );
}

export default function Layout() {
  const navigate = useNavigate();

  // An invite link opened before signing in waits here until the person is in.
  useEffect(() => {
    try {
      if (sessionStorage.getItem('zeno_join')) navigate('/join');
    } catch { /* private mode */ }
  }, [navigate]);
  const { theme, isDark, toggleTheme } = useTheme();
  const [profileOpen, setProfileOpen] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [unmatched, setUnmatched] = useState(null);
  const [sync, setSync] = useState(null);
  const [plan, setPlan] = useState(null);
  const user = useCurrentUser();
  // The businesses this person can act in come from the server, not the
  // cached sign-in: an invite accepted a minute ago must show up now.
  const [memberships, setMemberships] = useState(() => user?.memberships || []);
  useEffect(() => {
    api.get('/team/memberships').then((r) => setMemberships(r.data.memberships || [])).catch(() => {});
  }, []);
  const acting = getActingBusiness();
  const membership = (acting && user && acting !== user.id) ? memberships.find((m) => m.business_id === acting) || null : null;
  const role = membership?.role || 'owner';
  const visible = (items) => items.filter((n) => !ROLE_NAV[role] || ROLE_NAV[role].has(n.to));
  const firstName = userFirstName(user);
  const email = userEmail(user);
  const founderEmails = (import.meta.env.VITE_ADMIN_EMAILS || '')
    .split(',')
    .map((e) => e.trim().toLowerCase())
    .filter(Boolean);
  const isFounder = email && founderEmails.includes(email.toLowerCase());
  // Founders, and anyone granted the reviewer role (utils/staff on the server).
  const canReview = isFounder || Boolean(user?.is_reviewer);

  // The real connection behind the sync pill, or nothing. Most recently
  // synced wins when there are several, because that is the one a customer
  // would be asking about.
  useEffect(() => {
    let active = true;
    bankAPI.connections()
      .then((res) => {
        if (!active) return;
        const connections = res.data?.connections || [];
        if (!connections.length) { setSync(null); return; }
        const newest = connections.reduce((best, c) => (
          !best || (c.last_synced_at || '') > (best.last_synced_at || '') ? c : best
        ), null);
        const when = newest.last_synced_at ? new Date(newest.last_synced_at) : null;
        const ageDays = when ? (Date.now() - when.getTime()) / 86400000 : null;
        setSync({
          institution_name: newest.institution_name || 'Bank',
          synced_label: when
            ? `synced ${when.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}`
            : '',
          stale: ageDays != null && ageDays > 7,
        });
      })
      .catch(() => { if (active) setSync(null); });
    return () => { active = false; };
  }, []);

  // Real Banks badge — count of unmatched charges; hidden if none / no bank
  useEffect(() => {
    let active = true;
    bankAPI.transactions('unmatched', 200)
      .then((res) => { if (active) setUnmatched(res.data?.transactions?.length || 0); })
      .catch(() => { if (active) setUnmatched(0); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    const loadPlan = () => {
      accountAPI.plan()
        .then((res) => {
          if (!active) return;
          setPlan(res.data);
          // Someone else's books show in that business's currency.
          setActingCurrency(getActingBusiness() && res.data?.currency ? res.data.currency : null);
        })
        .catch(() => {});
    };
    const onUserUpdated = () => {
      loadPlan();
    };
    loadPlan();
    window.addEventListener('zeno:user-updated', onUserUpdated);
    return () => {
      active = false;
      window.removeEventListener('zeno:user-updated', onUserUpdated);
    };
  }, []);

  const isPro = plan?.is_paid || user?.subscription_status === 'active';

  const badges = { unmatched };

  const navBtnStyle = (isActive) => ({
    display: 'flex', alignItems: 'center', gap: 11, width: '100%', padding: '9px 10px',
    borderRadius: 10, border: `1px solid ${isActive ? 'var(--accBd)' : 'transparent'}`,
    background: isActive ? 'var(--accSoft)' : 'transparent',
    color: isActive ? 'var(--accTxt)' : 'var(--sub)',
    font: '600 13.5px "Hanken Grotesk",sans-serif', cursor: 'pointer', textAlign: 'left',
  });

  const closeMobile = () => setSidebarOpen(false);

  const handleSignOut = () => {
    setProfileOpen(false);
    logout();
    navigate('/login');
  };

  return (
    <div className="zeno-console zc-shell" data-theme={theme} style={{ '--acc': '#2DD4BF', '--accD': '#0E8C80' }}>
      {/* backdrop for mobile drawer */}
      <div className={`zc-backdrop ${sidebarOpen ? 'zc-open' : ''}`} onClick={closeMobile} />

      {/* ══ SIDEBAR ══ */}
      <aside className={`zc-sidebar ${sidebarOpen ? 'zc-open' : ''}`} style={{ display: 'flex', flexDirection: 'column', background: 'var(--panel)', borderRight: '1px solid var(--line)', padding: '20px 14px 14px', overflowY: 'auto' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '2px 8px 18px', borderBottom: '1px solid var(--line)' }}>
          <ZenoMark />
          <div>
            <div style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: 17, letterSpacing: '-.02em', color: 'var(--hd)', lineHeight: 1 }}>Zeno</div>
            <div style={{ font: "600 8.5px 'JetBrains Mono',monospace", letterSpacing: '.14em', color: 'var(--mut)', textTransform: 'uppercase', marginTop: 3 }}>Console</div>
          </div>
        </div>

        <BusinessSwitcher user={user} memberships={memberships} navigate={navigate} />
        {membership && (
          <div style={{ fontSize: 11.5, color: 'var(--sub)', padding: '6px 8px 0', lineHeight: 1.45 }}>You are {membership.role === 'accountant' ? 'the accountant' : 'staff'} in {membership.business}'s books.</div>
        )}

        <nav style={{ display: 'flex', flexDirection: 'column', gap: 2, marginTop: 14 }}>
          {visible(NAV).map((n) => (
            <NavLink key={n.to} to={n.to} onClick={closeMobile} className={({ isActive }) => `zc-navbtn ${isActive ? 'zc-active' : ''}`} style={({ isActive }) => navBtnStyle(isActive)}>
              <Icon path={n.icon} size={16} />
              <span style={{ flex: 1 }}>{n.label}</span>
              {n.badgeKey && badges[n.badgeKey] > 0 && (
                <span style={{ font: "700 10px 'JetBrains Mono',monospace", background: 'rgba(242,97,107,.15)', color: '#F2616B', border: '1px solid rgba(242,97,107,.3)', padding: '2px 6px', borderRadius: 6 }}>{badges[n.badgeKey]}</span>
              )}
            </NavLink>
          ))}
        </nav>

        <div style={{ font: "600 9px 'JetBrains Mono',monospace", letterSpacing: '.16em', color: 'var(--mut)', textTransform: 'uppercase', padding: '18px 10px 8px' }}>Workspace</div>
        <nav style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
          {visible(NAV2).map((n) => (
            n.marketing ? (
              <Link key={n.to} to={n.to} onClick={closeMobile} className="zc-navbtn" style={{ ...navBtnStyle(false), padding: '8px 10px', fontSize: 13, textDecoration: 'none' }}>
                <Icon path={n.icon} size={15} />
                <span>{n.label}</span>
              </Link>
            ) : (
              <NavLink key={n.to} to={n.to} onClick={closeMobile} className={({ isActive }) => `zc-navbtn ${isActive ? 'zc-active' : ''}`} style={({ isActive }) => ({ ...navBtnStyle(isActive), padding: '8px 10px', fontSize: 13 })}>
                <Icon path={n.icon} size={15} />
                <span>{n.label}</span>
              </NavLink>
            )
          ))}
        </nav>

        <div style={{ marginTop: 'auto', paddingTop: 14 }}>
          <div style={{ border: '1px solid var(--accBd)', background: 'var(--accSoft)', borderRadius: 12, padding: '11px 12px' }}>
            {isPro ? (
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <Icon path={ICONS.price} size={16} stroke="var(--accTxt)" />
                <div style={{ flex: 1 }}>
                  {/* Named from the plan itself, so a legacy $8 Pro subscriber
                      sees the truth about their own plan rather than a
                      hardcoded tier name that no longer exists. */}
                  <div style={{ fontWeight: 700, fontSize: 12.5, color: 'var(--txt)' }}>{plan?.tier_name || 'Zeno Tax'}</div>
                  <div style={{ fontSize: 11, color: 'var(--sub)' }}>
                    {plan?.is_legacy_pro ? 'Original plan — $8/mo, kept' : 'Deductions, set-aside and clean books'}
                  </div>
                </div>
              </div>
            ) : (
              <>
                <div style={{ fontWeight: 700, fontSize: 12.5, color: 'var(--txt)' }}>Free plan</div>
                <div style={{ fontSize: 11, color: 'var(--sub)', marginTop: 4, lineHeight: 1.45 }}>
                  Unlimited scanning. Add Zeno Tax to see what you can deduct and
                  what you owe each quarter.
                </div>
                <Link to="/pricing" style={{ display: 'inline-block', marginTop: 10, fontWeight: 700, fontSize: 11.5, color: 'var(--accTxt)', textDecoration: 'none' }}>
                  Get Zeno Tax — {plan?.currency_symbol || '$'}{plan?.prices?.tax?.monthly ?? 29}/mo →
                </Link>
              </>
            )}
          </div>

          <div style={{ position: 'relative' }}>
            {profileOpen && (
              <div style={{ position: 'absolute', bottom: 46, left: 0, right: 0, background: 'var(--panel)', border: '1px solid var(--chipbd)', borderRadius: 12, boxShadow: '0 18px 40px -12px rgba(0,0,0,.5)', padding: 6, zIndex: 30 }} className="zc-up">
                <div style={{ padding: '9px 10px 8px', borderBottom: '1px solid var(--line)' }}>
                  <div style={{ fontWeight: 700, fontSize: 13, color: 'var(--txt)' }}>{firstName}</div>
                  <div style={{ font: "500 10px 'JetBrains Mono',monospace", color: 'var(--mut)', marginTop: 2 }}>{email}</div>
                </div>
                <button type="button" className="zc-menuitem" onClick={() => { setProfileOpen(false); navigate('/pricing'); }} style={menuItemStyle('var(--txt)')}>
                  <Icon path={ICONS.price} size={14} />Pricing &amp; upgrade
                </button>
                <button type="button" className="zc-menuitem" onClick={() => { setProfileOpen(false); navigate('/settings'); }} style={menuItemStyle('var(--txt)')}>
                  <Icon path={ICONS.user} size={14} />Profile &amp; settings
                </button>
                <button type="button" className="zc-menuitem" onClick={() => { toggleTheme(); }} style={menuItemStyle('var(--txt)')}>
                  <Icon path={isDark ? ICONS.sun : ICONS.moon} size={14} />{isDark ? 'Switch to light mode' : 'Switch to dark mode'}
                </button>
                <button type="button" className="zc-menuitem" onClick={() => { setProfileOpen(false); navigate('/help'); }} style={menuItemStyle('var(--txt)')}>
                  <Icon path={ICONS.help} size={14} />About Zeno
                </button>
                {/* Links only. The server decides who may review what, and
                    a reviewer sees just the customers assigned to them. */}
                {canReview && (
                  <button type="button" className="zc-menuitem" onClick={() => { setProfileOpen(false); navigate('/review'); }} style={menuItemStyle('var(--accTxt)')}>
                    <Icon path={ICONS.books} size={14} />Review desk
                  </button>
                )}
                {isFounder && (
                  <button type="button" className="zc-menuitem" onClick={() => { setProfileOpen(false); navigate('/admin'); }} style={menuItemStyle('var(--accTxt)')}>
                    <Icon path={ICONS.ana} size={14} />Founder admin
                  </button>
                )}
                <button type="button" className="zc-menuitem" onClick={handleSignOut} style={menuItemStyle('#F2616B')}>
                  <Icon path={ICONS.out} size={14} />Sign out
                </button>
              </div>
            )}
            <button type="button" onClick={() => setProfileOpen((v) => !v)} style={{ display: 'flex', alignItems: 'center', gap: 9, width: '100%', padding: '10px 8px 4px', background: 'transparent', border: 'none', cursor: 'pointer', textAlign: 'left', borderRadius: 10 }}>
              <UserAvatar user={user} size={28} radius={8} fontSize={12} />
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontWeight: 600, fontSize: 12.5, color: 'var(--txt)' }}>{firstName}</div>
                <div style={{ font: "500 9.5px 'JetBrains Mono',monospace", color: 'var(--mut)' }}>{email}</div>
              </div>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--mut)" strokeWidth="2" strokeLinecap="round" style={{ transform: `rotate(${profileOpen ? 180 : 0}deg)`, transition: 'transform .18s' }}><path d="M6 15l6-6 6 6" /></svg>
            </button>
          </div>
        </div>
      </aside>

      {/* ══ MAIN ══ */}
      <div style={{ display: 'flex', flexDirection: 'column', minWidth: 0, overflow: 'hidden' }}>
        <header style={{ display: 'flex', alignItems: 'center', gap: 14, padding: '0 24px', height: 58, borderBottom: '1px solid var(--line)', background: 'var(--panel)', flexShrink: 0 }}>
          <button type="button" className="zc-hamburger" onClick={() => setSidebarOpen(true)} aria-label="Open menu" style={{ alignItems: 'center', justifyContent: 'center', width: 34, height: 34, background: 'var(--chip)', color: 'var(--sub)', border: '1px solid var(--chipbd)', borderRadius: 9, cursor: 'pointer', flexShrink: 0 }}>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M4 7h16M4 12h16M4 17h16" /></svg>
          </button>
          <div style={{ flex: 1, maxWidth: 420, position: 'relative' }}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--mut)" strokeWidth="2" strokeLinecap="round" style={{ position: 'absolute', left: 12, top: '50%', transform: 'translateY(-50%)' }}><circle cx="11" cy="11" r="7" /><path d="M20 20l-3.5-3.5" /></svg>
            <input type="text" placeholder="Search vendors, receipts, charges…" className="zc-focusbd" style={{ width: '100%', background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 9, padding: '8px 60px 8px 34px', fontFamily: 'inherit', fontSize: 13, color: 'var(--txt)', outline: 'none' }} />
            <span style={{ position: 'absolute', right: 10, top: '50%', transform: 'translateY(-50%)', font: "600 10px 'JetBrains Mono',monospace", color: 'var(--mut)', border: '1px solid var(--chipbd)', borderRadius: 5, padding: '2px 5px' }}>⌘K</span>
          </div>
          <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 10 }}>
            {/* Was hardcoded to "Tartan Bank · synced Jul 16" from the design
                mockup, and shown to every account including ones with no bank
                at all. A finance product inventing a connection and a sync
                date is the exact opposite of what it is selling. Now it
                reflects the real connection, or says nothing. */}
            {sync?.institution_name && (
              <span className="zc-syncpill" style={{ display: 'inline-flex', alignItems: 'center', gap: 7, font: "600 10.5px 'JetBrains Mono',monospace", color: 'var(--sub)', background: 'var(--chip)', border: '1px solid var(--chipbd)', padding: '6px 11px', borderRadius: 8 }}>
                <span className="zc-blink" style={{ width: 6, height: 6, borderRadius: '50%', background: sync.stale ? 'var(--mut)' : 'var(--acc)' }} />
                {sync.institution_name}{sync.synced_label ? ` · ${sync.synced_label}` : ''}
              </span>
            )}
            <button type="button" onClick={toggleTheme} title="Toggle theme" className="zc-hoverbd" style={{ display: 'inline-flex', alignItems: 'center', justifyContent: 'center', width: 34, height: 34, background: 'var(--chip)', color: 'var(--sub)', border: '1px solid var(--chipbd)', borderRadius: 9, cursor: 'pointer' }}>
              <Icon path={isDark ? ICONS.sun : ICONS.moon} size={15} />
            </button>
            <button type="button" onClick={() => navigate('/expenses?upload=1')} className="zc-hoverbd zc-uploadbtn" style={{ display: 'inline-flex', alignItems: 'center', gap: 7, background: 'var(--chip)', color: 'var(--txt)', border: '1px solid var(--chipbd)', borderRadius: 9, padding: '8px 13px', fontFamily: 'inherit', fontWeight: 600, fontSize: 12.5, cursor: 'pointer' }}>
              <Icon path={ICONS.upload} size={13} width={2} />Upload receipt
            </button>
            <button type="button" onClick={() => navigate('/expenses?add=1')} className="zc-lift" style={{ display: 'inline-flex', alignItems: 'center', gap: 7, background: 'linear-gradient(145deg,#16B8A6,#0E8C80)', color: '#fff', border: '1px solid rgba(255,255,255,.14)', borderRadius: 9, padding: '8px 13px', fontFamily: 'inherit', fontWeight: 700, fontSize: 12.5, cursor: 'pointer', boxShadow: '0 8px 18px -8px rgba(14,140,128,.7)' }}>
              <Icon path={ICONS.plus} size={13} width={2.4} />Add expense
            </button>
          </div>
        </header>

        <main style={{ flex: 1, overflowY: 'auto', padding: '26px 28px 40px' }}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}

function menuItemStyle(color) {
  return { display: 'flex', alignItems: 'center', gap: 10, width: '100%', padding: '8px 10px', border: 'none', background: 'transparent', color, fontFamily: 'inherit', fontWeight: 600, fontSize: 12.5, cursor: 'pointer', textAlign: 'left', borderRadius: 8 };
}
