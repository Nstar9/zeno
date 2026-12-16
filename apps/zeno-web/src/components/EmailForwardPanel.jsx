import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';

import { emailReceiptAPI } from '../services/api';
import { cardBase } from './console/styles';
import { ICONS, iconSvgProps } from '../constants/consoleIcons';

const Icon = ({ path, size = 16, stroke = 'currentColor', width }) => (
  <svg width={size} height={size} {...iconSvgProps} stroke={stroke} strokeWidth={width || iconSvgProps.strokeWidth}>
    <path d={path} />
  </svg>
);

export default function EmailForwardPanel({ compact = false, isPro = false }) {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [info, setInfo] = useState(null);
  const [proRequired, setProRequired] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);

    if (!isPro) {
      setProRequired(true);
      setInfo(null);
      setLoading(false);
      return undefined;
    }

    emailReceiptAPI.getAddress()
      .then((res) => {
        if (active) {
          setInfo(res.data);
          setProRequired(false);
        }
      })
      .catch((err) => {
        if (!active) return;
        if (err.response?.status === 403) {
          setProRequired(true);
          setInfo(err.response.data || null);
        }
      })
      .finally(() => { if (active) setLoading(false); });

    return () => { active = false; };
  }, [isPro]);

  const copyAddress = async () => {
    if (!info?.email) return;
    try {
      await navigator.clipboard.writeText(info.email);
      toast.success('Forwarding address copied');
    } catch {
      toast.error('Could not copy — select and copy manually');
    }
  };

  const padding = compact ? '16px 18px' : '18px 20px';

  return (
    <div style={{ ...cardBase, overflow: 'hidden' }}>
      <div style={{ padding, borderBottom: proRequired || info ? '1px solid var(--line2)' : 'none' }}>
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: 12 }}>
          <span style={{ width: 36, height: 36, borderRadius: 10, background: 'var(--accSoft)', border: '1px solid var(--accBd)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
            <Icon path={ICONS.mail} size={17} stroke="var(--accTxt)" />
          </span>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ fontWeight: 700, fontSize: compact ? 13.5 : 14, color: 'var(--txt)' }}>Email receipt forwarding</div>
            <div style={{ fontSize: 12.5, color: 'var(--sub)', marginTop: 4, lineHeight: 1.5 }}>
              Forward Uber, Amazon, and SaaS receipts by email — Zeno logs them automatically. <strong style={{ color: 'var(--txt)' }}>Pro feature.</strong>
            </div>
          </div>
        </div>
      </div>

      {loading && (
        <div style={{ padding, fontSize: 13, color: 'var(--sub)' }}>Loading your forwarding address…</div>
      )}

      {!loading && proRequired && (
        <div style={{ padding }}>
          <p style={{ margin: 0, fontSize: 13, lineHeight: 1.55, color: 'var(--sub)' }}>
            Upgrade to Pro to get a personal address like <code style={{ fontSize: 12 }}>user-xxxx@receipts.zeno.example.com</code> and forward receipt emails from Gmail or Outlook.
          </p>
          <button type="button" onClick={() => navigate('/pricing')} style={{ marginTop: 12, fontWeight: 600, fontSize: 12, color: '#fff', background: 'var(--accD)', border: 'none', borderRadius: 8, padding: '8px 14px', cursor: 'pointer', fontFamily: 'inherit' }}>
            Get Zeno Tax — $29/mo
          </button>
        </div>
      )}

      {!loading && info?.email && (
        <div style={{ padding }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 12 }}>
            <span style={{
              font: "600 10px 'JetBrains Mono',monospace",
              textTransform: 'uppercase',
              letterSpacing: '.08em',
              padding: '3px 8px',
              borderRadius: 999,
              color: info.inbound_active ? '#1F9D6B' : '#B7791F',
              background: info.inbound_active ? 'rgba(31,157,107,.12)' : 'rgba(183,121,31,.12)',
            }}>
              {info.inbound_active ? 'Live' : 'Address ready · processing setup'}
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <code style={{ flex: 1, minWidth: 0, font: "500 12px 'JetBrains Mono',monospace", color: 'var(--txt)', background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 8, padding: '10px 12px', wordBreak: 'break-all' }}>
              {info.email}
            </code>
            <button type="button" onClick={copyAddress} style={{ fontWeight: 600, fontSize: 12, color: 'var(--accTxt)', background: 'var(--accSoft)', border: '1px solid var(--accBd)', borderRadius: 8, padding: '8px 12px', cursor: 'pointer', fontFamily: 'inherit', flexShrink: 0 }}>
              Copy
            </button>
          </div>

          {info.status_message && (
            <p style={{ margin: '12px 0 0', fontSize: 12.5, lineHeight: 1.55, color: 'var(--sub)' }}>{info.status_message}</p>
          )}

          <ol style={{ margin: '14px 0 0', paddingLeft: 18, color: 'var(--sub)', fontSize: 12.5, lineHeight: 1.6 }}>
            {(info.instructions || []).map((step) => (
              <li key={step} style={{ marginBottom: 6 }}>{step}</li>
            ))}
          </ol>

          {info.tip && (
            <p style={{ margin: '12px 0 0', fontSize: 12, color: 'var(--mut)' }}>{info.tip}</p>
          )}
        </div>
      )}
    </div>
  );
}
