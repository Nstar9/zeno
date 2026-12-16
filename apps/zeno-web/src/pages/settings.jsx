import { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import toast from 'react-hot-toast';

import { accountAPI, billingAPI } from '../services/api';
import { confirmProUpgrade } from '../utils/session';
import { useCurrentUser, userFirstName, userEmail } from '../hooks/useCurrentUser';
import UserAvatar from '../components/UserAvatar';
import EmailForwardPanel from '../components/EmailForwardPanel';
import WhatsAppPanel from '../components/WhatsAppPanel';
import BusinessProfileForm from '../components/BusinessProfileForm';
import TeamCard from '../components/TeamCard';
import { usePreferences } from '../contexts/PreferencesContext';
import { useTheme } from '../contexts/ThemeContext';
import { PageHeader, ScreenWrap } from '../components/console/ui';
import { cardBase } from '../components/console/styles';

const CURRENCIES = ['USD', 'EUR', 'GBP', 'INR', 'CAD', 'AUD'];
const NOTIF_KEY = 'zeno-notif-prefs';

function loadNotifs() {
  try { return { missing: true, digest: true, budget: false, ...JSON.parse(localStorage.getItem(NOTIF_KEY) || '{}') }; }
  catch { return { missing: true, digest: true, budget: false }; }
}

export default function Settings() {
  const user = useCurrentUser();
  const [searchParams, setSearchParams] = useSearchParams();
  const { preferences, updatePreferences } = usePreferences();
  const { isDark, setTheme } = useTheme();

  const [notifs, setNotifs] = useState(loadNotifs);
  const [exporting, setExporting] = useState(false);
  const [plan, setPlan] = useState(user?.plan || null);
  const [billingLoading, setBillingLoading] = useState(false);

  useEffect(() => {
    if (user?.plan) setPlan(user.plan);
  }, [user]);

  useEffect(() => {
    let active = true;

    const refreshPlan = async () => {
      if (searchParams.get('billing') === 'success') {
        toast.success('Welcome to Zeno Pro!');
        setSearchParams({}, { replace: true });
        const updated = await confirmProUpgrade();
        if (active && updated) {
          setPlan(updated.plan || null);
          return;
        }
      }
      accountAPI.plan()
        .then((res) => { if (active) setPlan(res.data); })
        .catch(() => {});
    };

    refreshPlan();
    return () => { active = false; };
  }, [searchParams, setSearchParams]);

  const isPro = plan?.is_paid || user?.subscription_status === 'active';

  const handleUpgrade = async () => {
    setBillingLoading(true);
    try {
      const res = await billingAPI.checkout();
      if (res.data?.url) window.location.href = res.data.url;
      else toast.error('Could not start checkout.');
    } catch (err) {
      toast.error(err.response?.data?.message || 'Checkout unavailable.');
    } finally {
      setBillingLoading(false);
    }
  };

  const handleManageBilling = async () => {
    setBillingLoading(true);
    try {
      const res = await billingAPI.portal();
      if (res.data?.url) window.location.href = res.data.url;
      else toast.error('Billing portal unavailable.');
    } catch (err) {
      toast.error(err.response?.data?.message || 'Billing portal unavailable.');
    } finally {
      setBillingLoading(false);
    }
  };

  const firstName = userFirstName(user);
  const email = userEmail(user);
  const currency = preferences.currency || 'USD';

  const toggleNotif = (key) => {
    setNotifs((prev) => {
      const next = { ...prev, [key]: !prev[key] };
      try { localStorage.setItem(NOTIF_KEY, JSON.stringify(next)); } catch { /* ignore */ }
      return next;
    });
  };

  const cycleCurrency = () => {
    const idx = CURRENCIES.indexOf(currency);
    const next = CURRENCIES[(idx + 1) % CURRENCIES.length];
    updatePreferences({ ...preferences, currency: next });
    toast.success(`Currency set to ${next}`);
  };

  const handleExport = async () => {
    setExporting(true);
    const toastId = toast.loading('Preparing your export…');
    try {
      const res = await accountAPI.exportData();
      const blob = res.data instanceof Blob ? res.data : new Blob([JSON.stringify(res.data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'zeno-export.json';
      a.click();
      URL.revokeObjectURL(url);
      toast.success('Export downloaded', { id: toastId });
    } catch {
      toast.error('Export failed — try again shortly.', { id: toastId });
    } finally {
      setExporting(false);
    }
  };

  const seg = (active) => ({ font: "600 11.5px 'Hanken Grotesk',sans-serif", color: active ? 'var(--onAcc)' : 'var(--sub)', background: active ? 'var(--accD)' : 'transparent', border: 'none', padding: '6px 14px', borderRadius: 7, cursor: 'pointer', fontFamily: 'inherit' });

  const workspaceRows = [
    { label: 'Workspace name', sub: 'Shown to teammates and on exports', value: 'Zeno HQ', action: () => toast('Workspace naming is coming to the console.') },
    { label: 'Currency', sub: 'All amounts convert to this', value: currency, action: cycleCurrency },
    { label: 'Fiscal year start', sub: 'Used for deduction estimates', value: 'JANUARY', action: () => toast('Fiscal-year config is coming to the console.') },
  ];

  const notifRows = [
    { key: 'missing', label: 'Missing-receipt alerts', sub: 'Weekly nudge when bank charges lack receipts' },
    { key: 'digest', label: 'Monthly digest', sub: 'Spend summary and deduction estimate, first of the month' },
    { key: 'budget', label: 'Budget warnings', sub: 'Alert at 80% of any category limit' },
  ];

  return (
    <ScreenWrap width={760}>
      <PageHeader title="Settings" />

      {/* profile */}
      <div style={{ ...cardBase, padding: 20, marginTop: 22, display: 'flex', alignItems: 'center', gap: 16 }}>
        <UserAvatar user={user} size={52} radius={14} fontSize={20} />
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ fontWeight: 700, fontSize: 16, color: 'var(--hd)' }}>{firstName}</div>
          <div style={{ font: "500 11px 'JetBrains Mono',monospace", color: 'var(--mut)', marginTop: 3 }}>
            {email || 'Loading profile…'}{email ? ' · Owner' : ''}
          </div>
        </div>
      </div>

      {/* plan / billing */}
      <div style={{ ...cardBase, marginTop: 14, overflow: 'hidden' }}>
        <SectionTitle>Plan & billing</SectionTitle>
        <div style={{ padding: '14px 20px', display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
          <div style={{ flex: 1, minWidth: 200 }}>
            <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--txt)' }}>
              {plan?.tier_name || (isPro ? 'Zeno Tax' : 'Free plan')}
            </div>
            <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 2 }}>
              {plan?.plan_note || plan?.legacy_note
                || (isPro
                  ? `Your plan is active at ${plan?.currency_symbol || '$'}${plan?.price_monthly ?? 29}/mo.`
                  : 'Unlimited scanning. Add Zeno Tax for deductions and quarterly estimates.')}
            </div>
          </div>
          {plan?.is_pilot ? null : isPro ? (
            <button type="button" onClick={handleManageBilling} disabled={billingLoading} style={{ fontWeight: 600, fontSize: 12, color: 'var(--accTxt)', border: '1px solid var(--chipbd)', background: 'var(--chip)', padding: '7px 13px', borderRadius: 8, cursor: 'pointer', fontFamily: 'inherit' }}>
              {billingLoading ? 'Loading…' : 'Manage billing'}
            </button>
          ) : (
            <button type="button" onClick={handleUpgrade} disabled={billingLoading} style={{ fontWeight: 600, fontSize: 12, color: '#fff', border: 'none', background: 'var(--accD)', padding: '7px 13px', borderRadius: 8, cursor: 'pointer', fontFamily: 'inherit' }}>
              {billingLoading ? 'Loading…' : `Get Zeno Tax — ${plan?.currency_symbol || '$'}${plan?.prices?.tax?.monthly ?? 29}/mo`}
            </button>
          )}
        </div>
      </div>

      <div style={{ marginTop: 14 }}>
        <EmailForwardPanel isPro={isPro} />
      </div>

      <div style={{ marginTop: 14 }}>
        <WhatsAppPanel />
      </div>

      {/* your business */}
      <div style={{ ...cardBase, marginTop: 14, overflow: 'hidden' }}>
        <SectionTitle>Your business</SectionTitle>
        <div style={{ padding: '14px 20px' }}>
          <BusinessProfileForm />
        </div>
      </div>

      {/* appearance */}
      <div id="people" style={{ ...cardBase, marginTop: 14, overflow: 'hidden', scrollMarginTop: 80 }}>
        <SectionTitle>People in your books</SectionTitle>
        <TeamCard />
      </div>

      <div style={{ ...cardBase, marginTop: 14, overflow: 'hidden' }}>
        <SectionTitle>Appearance</SectionTitle>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '14px 20px' }}>
          <div style={{ flex: 1 }}>
            <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--txt)' }}>Theme</div>
            <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 2 }}>Dark is easier at night; light suits daytime bookkeeping.</div>
          </div>
          <div style={{ display: 'inline-flex', background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 9, padding: 3, gap: 2 }}>
            <button type="button" onClick={() => setTheme('dark')} style={seg(isDark)}>Dark</button>
            <button type="button" onClick={() => setTheme('light')} style={seg(!isDark)}>Light</button>
          </div>
        </div>
      </div>

      {/* workspace */}
      <div style={{ ...cardBase, marginTop: 14, overflow: 'hidden' }}>
        <SectionTitle>Workspace</SectionTitle>
        {workspaceRows.map((r) => (
          <div key={r.label} style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '13px 20px', borderBottom: '1px solid var(--line2)' }}>
            <div style={{ flex: 1 }}>
              <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--txt)' }}>{r.label}</div>
              <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 2 }}>{r.sub}</div>
            </div>
            <span style={{ font: "600 11.5px 'JetBrains Mono',monospace", color: 'var(--b2)' }}>{r.value}</span>
            <button type="button" onClick={r.action} style={{ fontWeight: 600, fontSize: 12, color: 'var(--accTxt)', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'inherit' }}>Change</button>
          </div>
        ))}
      </div>

      {/* notifications */}
      <div style={{ ...cardBase, marginTop: 14, overflow: 'hidden' }}>
        <SectionTitle>Notifications</SectionTitle>
        {notifRows.map((n) => {
          const on = notifs[n.key];
          return (
            <div key={n.key} style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '13px 20px', borderBottom: '1px solid var(--line2)' }}>
              <div style={{ flex: 1 }}>
                <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--txt)' }}>{n.label}</div>
                <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 2 }}>{n.sub}</div>
              </div>
              <button type="button" role="switch" aria-checked={on} onClick={() => toggleNotif(n.key)} style={{ width: 38, height: 22, borderRadius: 12, border: `1px solid ${on ? 'var(--accD)' : 'var(--chipbd)'}`, background: on ? 'var(--accD)' : 'var(--chip)', cursor: 'pointer', position: 'relative', padding: 0, transition: 'background .15s' }}>
                <span style={{ position: 'absolute', top: 2, left: on ? 18 : 2, width: 16, height: 16, borderRadius: '50%', background: '#fff', boxShadow: '0 1px 3px rgba(0,0,0,.3)', transition: 'left .15s' }} />
              </button>
            </div>
          );
        })}
      </div>

      {/* export */}
      <div style={{ background: 'rgba(242,97,107,.04)', border: '1px solid rgba(242,97,107,.2)', borderRadius: 14, marginTop: 14, padding: '14px 20px', display: 'flex', alignItems: 'center', gap: 12 }}>
        <div style={{ flex: 1 }}>
          <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--txt)' }}>Export all data</div>
          <div style={{ fontSize: 12, color: 'var(--redSub)', marginTop: 2 }}>Download every receipt, charge, and report.</div>
        </div>
        <button type="button" onClick={handleExport} disabled={exporting} style={{ fontWeight: 600, fontSize: 12, color: '#F2616B', border: '1px solid rgba(242,97,107,.35)', background: 'transparent', padding: '7px 13px', borderRadius: 8, cursor: 'pointer', fontFamily: 'inherit', opacity: exporting ? 0.6 : 1 }}>{exporting ? 'Exporting…' : 'Export'}</button>
      </div>
    </ScreenWrap>
  );
}

function SectionTitle({ children }) {
  return <div style={{ padding: '14px 20px', borderBottom: '1px solid var(--line)', fontWeight: 700, fontSize: 14, color: 'var(--txt)' }}>{children}</div>;
}
