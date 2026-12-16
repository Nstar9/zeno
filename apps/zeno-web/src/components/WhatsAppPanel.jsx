import { useEffect, useState } from 'react';
import toast from 'react-hot-toast';

import api from '../services/api';
import { cardBase } from './console/styles';
import { formatLongDate } from '../utils/formatters';

/**
 * WhatsApp opt-in for the close agents' messages.
 *
 * Consent is explicit and given with the number every time: Meta requires it,
 * and a number typed without it is not permission. Turning it off takes one
 * tap and takes effect before the next message.
 */
export default function WhatsAppPanel() {
  const [state, setState] = useState(null);
  const [number, setNumber] = useState('');
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get('/account/whatsapp').then((res) => setState(res.data)).catch(() => setState(null));
  }, []);

  const save = async () => {
    setBusy(true);
    try {
      const { data } = await api.put('/account/whatsapp', { number, consent });
      setState(data);
      setNumber('');
      setConsent(false);
      toast.success('WhatsApp is on for your books.');
    } catch (err) {
      toast.error(err.response?.data?.message || 'Could not save that number.');
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    setBusy(true);
    try {
      const { data } = await api.delete('/account/whatsapp');
      setState(data);
      toast.success('WhatsApp messages are off.');
    } catch {
      toast.error('Could not turn WhatsApp off. Try again.');
    } finally {
      setBusy(false);
    }
  };

  if (!state) return null;
  const on = Boolean(state.number && state.opted_in_at);

  return (
    <div style={{ ...cardBase, overflow: 'hidden' }}>
      <div style={{ padding: '14px 20px', borderBottom: '1px solid var(--line)', fontWeight: 700, fontSize: 14, color: 'var(--txt)' }}>WhatsApp</div>
      <div style={{ padding: '14px 20px' }}>
        <div style={{ fontSize: 12.5, color: 'var(--sub)', lineHeight: 1.6 }}>
          Get the questions Zeno needs answered to close your month on WhatsApp, as well as by email.
        </div>

        {on ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginTop: 12, flexWrap: 'wrap' }}>
            <div style={{ flex: 1, minWidth: 180 }}>
              <div style={{ font: "600 13px 'JetBrains Mono',monospace", color: 'var(--txt)' }}>{state.number}</div>
              <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 2 }}>
                On since {formatLongDate(state.opted_in_at.slice(0, 10))}
              </div>
            </div>
            <button type="button" onClick={remove} disabled={busy}
              style={{ fontWeight: 600, fontSize: 12, color: 'var(--txt)', border: '1px solid var(--chipbd)', background: 'var(--chip)', padding: '7px 13px', borderRadius: 8, cursor: 'pointer', fontFamily: 'inherit' }}>
              Turn off
            </button>
          </div>
        ) : (
          <div style={{ marginTop: 12, display: 'grid', gap: 10 }}>
            <input type="tel" inputMode="tel" autoComplete="tel" value={number} onChange={(e) => setNumber(e.target.value)}
              placeholder="+91 98123 45678" aria-label="WhatsApp number with country code"
              style={{ width: '100%', boxSizing: 'border-box', background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 8, padding: '9px 11px', color: 'var(--txt)', fontFamily: 'inherit', fontSize: 13.5 }} />
            <label style={{ display: 'flex', gap: 9, alignItems: 'flex-start', fontSize: 12.5, color: 'var(--sub)', lineHeight: 1.5, cursor: 'pointer' }}>
              <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} style={{ marginTop: 3 }} />
              Zeno may message me on WhatsApp about my books. I can turn this off here at any time.
            </label>
            <button type="button" onClick={save} disabled={busy || !consent || !number.trim()}
              style={{ justifySelf: 'start', fontWeight: 600, fontSize: 12, color: '#fff', border: 'none', background: 'var(--accD)', padding: '8px 14px', borderRadius: 8, cursor: busy || !consent || !number.trim() ? 'not-allowed' : 'pointer', opacity: busy || !consent || !number.trim() ? 0.55 : 1, fontFamily: 'inherit' }}>
              {busy ? 'Saving…' : 'Turn on WhatsApp'}
            </button>
          </div>
        )}

        {!state.available && (
          <div style={{ fontSize: 12, color: 'var(--mut)', marginTop: 10, lineHeight: 1.5 }}>
            WhatsApp delivery is still being set up. Your choice is saved and applies as soon as it is live;
            until then Zeno uses email.
          </div>
        )}
      </div>
    </div>
  );
}
