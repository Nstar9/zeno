import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';

import api from '../services/api';
import { usePreferences } from '../contexts/PreferencesContext';
import { formatCurrency as formatCurrencyUtil } from '../utils/formatters';
import { ScreenWrap } from '../components/console/ui';
import { cardBase, monoLabel } from '../components/console/styles';
import ReceiptUploader from '../components/ReceiptUploader';
import StatementImporter from '../components/StatementImporter';

/**
 * The first-run screen.
 *
 * Every feature in Zeno worked before this existed, and a new account still
 * landed on an empty dashboard with no idea where to start. The target from
 * the goal is five minutes from signup to a real number about your
 * own money, and this is the path that delivers it.
 *
 * It polls while receipts are being read, because the honest in-between state
 * -- "Zeno is reading this" -- is exactly the moment someone decides whether
 * the product is working or broken.
 */

const POLL_MS = 4000;

function StepRow({ step, index, active, onAction, fmt }) {
  const blocked = Boolean(step.blocked_on) && !step.done;

  return (
    <div
      style={{
        display: 'flex',
        gap: 14,
        padding: '18px 20px',
        borderBottom: '1px solid var(--line2)',
        opacity: blocked ? 0.55 : 1,
        background: active && !step.done ? 'var(--accSoft)' : 'transparent',
      }}
    >
      <span
        aria-hidden
        style={{
          flexShrink: 0, width: 24, height: 24, borderRadius: '50%',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          font: "700 11px 'JetBrains Mono',monospace",
          background: step.done ? 'var(--acc)' : 'var(--chip)',
          color: step.done ? '#fff' : 'var(--sub)',
          border: `1px solid ${step.done ? 'var(--acc)' : 'var(--chipbd)'}`,
        }}
      >
        {step.done ? '✓' : index + 1}
      </span>

      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ display: 'flex', alignItems: 'baseline', gap: 9, flexWrap: 'wrap' }}>
          <span style={{ fontWeight: 600, fontSize: 14, color: 'var(--txt)' }}>{step.title}</span>
          {step.requires_plan && !step.done && (
            <span style={{ font: "600 10px 'JetBrains Mono',monospace", letterSpacing: '.06em', textTransform: 'uppercase', color: 'var(--accTxt)', background: 'var(--accSoft)', border: '1px solid var(--accBd)', padding: '2px 7px', borderRadius: 5 }}>
              Zeno Tax
            </span>
          )}
        </div>
        <p style={{ fontSize: 13, color: 'var(--sub)', margin: '5px 0 0', lineHeight: 1.55 }}>
          {step.detail}
        </p>

        {step.done && step.value > 0 && (
          <p style={{ fontSize: 13, color: 'var(--accTxt)', margin: '7px 0 0', fontWeight: 600 }}>
            {fmt(step.value)} found so far
          </p>
        )}

        {!step.done && !blocked && (
          <button
            type="button"
            onClick={() => onAction(step.action)}
            style={{
              marginTop: 12, font: "600 13px 'Hanken Grotesk',system-ui,sans-serif",
              background: active ? 'var(--acc)' : 'transparent',
              color: active ? '#fff' : 'var(--accTxt)',
              border: `1px solid ${active ? 'var(--acc)' : 'var(--accBd)'}`,
              padding: '8px 15px', borderRadius: 9, cursor: 'pointer',
            }}
          >
            {step.action === 'add_income' ? 'Add income' : 'Get started'}
          </button>
        )}
      </div>
    </div>
  );
}

export default function Welcome() {
  const navigate = useNavigate();
  const { preferences } = usePreferences();
  const fmt = (a) => formatCurrencyUtil(a, preferences.currency);

  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [showUploader, setShowUploader] = useState(false);
  const [showImporter, setShowImporter] = useState(false);
  const pollRef = useRef(null);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get('/stats/onboarding');
      setStatus(data);
      return data;
    } catch {
      // Never a toast here. This screen is the first thing a new customer
      // sees; a red error on it is worse than a moment of nothing.
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  // Poll only while something is actually being read, and stop as soon as it
  // is not. A permanent timer on the first screen is a battery cost and a
  // request the server does not need.
  useEffect(() => {
    const busy = status?.receipts_reading > 0;
    if (!busy) {
      clearInterval(pollRef.current);
      return undefined;
    }
    pollRef.current = setInterval(load, POLL_MS);
    return () => clearInterval(pollRef.current);
  }, [status?.receipts_reading, load]);

  const handleAction = (action) => {
    if (action === 'add_spending') setShowUploader(true);
    else if (action === 'view_deductions') navigate('/dashboard');
    else if (action === 'add_income') {
      if (status?.is_paid) navigate('/banks');
      else navigate('/pricing');
    }
  };

  const activeIndex = status?.steps?.findIndex((s) => !s.done && !s.blocked_on) ?? -1;
  const headline = status?.headline;

  return (
    <ScreenWrap width={780}>
      <div style={{ padding: '8px 0 4px' }}>
        <div style={monoLabel}>Getting started</div>
        <h1 style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: 30, letterSpacing: '-.02em', color: 'var(--hd)', margin: '10px 0 0' }}>
          {status?.complete ? 'You are set up.' : 'Three steps to your first real number.'}
        </h1>
        <p style={{ fontSize: 14.5, color: 'var(--sub)', margin: '9px 0 0', lineHeight: 1.6, maxWidth: 560 }}>
          {status?.complete
            ? 'Zeno has your spending, your income and what you might deduct. Everything from here happens on its own.'
            : 'Add some spending and Zeno works out what you can deduct. It takes about five minutes and you can stop at any point — nothing is lost.'}
        </p>
      </div>

      {/* The headline is the whole point of this screen: the first true thing
          Zeno can say about this person's money. It appears only once there
          is one. */}
      {headline && (
        <div style={{ ...cardBase, padding: '20px 22px', marginTop: 20, borderColor: 'var(--accBd)', background: 'var(--accSoft)' }}>
          {headline.kind === 'reading' ? (
            <div style={{ display: 'flex', alignItems: 'center', gap: 11 }}>
              <span style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--accTxt)' }} />
              <span style={{ fontSize: 14.5, color: 'var(--txt)', fontWeight: 600 }}>{headline.text}</span>
            </div>
          ) : (
            <>
              <div style={{ fontSize: 13.5, color: 'var(--sub)' }}>{headline.text}</div>
              <div style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: 34, color: 'var(--accTxt)', marginTop: 4 }}>
                {fmt(headline.amount)}
              </div>
            </>
          )}
        </div>
      )}

      <div style={{ ...cardBase, marginTop: 16, overflow: 'hidden' }}>
        {loading && !status ? (
          <div style={{ padding: 20, fontSize: 13, color: 'var(--sub)' }}>Loading…</div>
        ) : (
          (status?.steps || []).map((step, index) => (
            <StepRow
              key={step.id}
              step={step}
              index={index}
              active={index === activeIndex}
              onAction={handleAction}
              fmt={fmt}
            />
          ))
        )}

        <div style={{ display: 'flex', gap: 10, padding: '16px 20px', flexWrap: 'wrap', alignItems: 'center' }}>
          <button
            type="button"
            onClick={() => setShowImporter(true)}
            style={{ font: "600 13px 'Hanken Grotesk',system-ui,sans-serif", background: 'transparent', color: 'var(--sub)', border: '1px solid var(--chipbd)', padding: '8px 15px', borderRadius: 9, cursor: 'pointer' }}
          >
            Import a bank statement
          </button>
          {/* Always available and never hidden: someone who wants to look
              around first should not have to fake a step to get past this. */}
          <button
            type="button"
            onClick={() => navigate('/dashboard')}
            style={{ font: "600 13px 'Hanken Grotesk',system-ui,sans-serif", background: 'transparent', color: 'var(--mut)', border: 'none', padding: '8px 6px', cursor: 'pointer' }}
          >
            Skip for now
          </button>
        </div>
      </div>

      {showUploader && (
        <ReceiptUploader
          onClose={() => { setShowUploader(false); load(); }}
          onSuccess={() => { setShowUploader(false); load(); }}
        />
      )}
      {showImporter && (
        <StatementImporter
          onClose={() => setShowImporter(false)}
          onSuccess={(summary) => {
            setShowImporter(false);
            toast.success(`Imported ${summary.imported} transaction${summary.imported === 1 ? '' : 's'}.`);
            load();
          }}
        />
      )}
    </ScreenWrap>
  );
}
