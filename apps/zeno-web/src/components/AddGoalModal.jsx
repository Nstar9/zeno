import { useEffect, useState } from 'react';
import { goalsAPI } from '../services/api';
import { usePreferences } from '../contexts/PreferencesContext';
import { formatCurrency as formatCurrencyUtil } from '../utils/formatters';
import { cardBase } from '../components/console/styles';

const INITIAL = {
  name: '',
  template: 'custom',
  target_amount: '',
  saved_amount: '0',
  target_date: '',
};

export default function AddGoalModal({ template, onClose, onSuccess }) {
  const { preferences } = usePreferences();
  const fmt = (a) => formatCurrencyUtil(a, preferences.currency);

  const [form, setForm] = useState({
    ...INITIAL,
    name: template?.default_name || '',
    template: template?.id || 'custom',
    target_amount: template?.suggested_target_amount ? String(template.suggested_target_amount) : '',
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    document.body.style.overflow = 'hidden';
    const onKey = (e) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', onKey);
    return () => {
      document.body.style.overflow = '';
      document.removeEventListener('keydown', onKey);
    };
  }, [onClose]);

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    if (!form.name.trim()) {
      setError('Give your goal a name');
      return;
    }
    const target = parseFloat(form.target_amount);
    if (!target || target <= 0) {
      setError('Enter a target amount greater than zero');
      return;
    }
    setLoading(true);
    try {
      await goalsAPI.create({
        name: form.name.trim(),
        template: form.template,
        target_amount: target,
        saved_amount: parseFloat(form.saved_amount) || 0,
        target_date: form.target_date || null,
      });
      onSuccess?.();
      onClose();
    } catch (err) {
      setError(err.response?.data?.error || 'Could not create goal');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ position: 'fixed', inset: 0, zIndex: 100, background: 'rgba(7,20,22,.45)', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 16 }} onClick={onClose}>
      <div style={{ ...cardBase, width: '100%', maxWidth: 440, padding: '22px 24px' }} onClick={(e) => e.stopPropagation()}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 18 }}>
          <h2 style={{ margin: 0, fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: 20, color: 'var(--hd)' }}>New savings goal</h2>
          <button type="button" onClick={onClose} style={{ background: 'none', border: 'none', color: 'var(--mut)', cursor: 'pointer', fontSize: 22, lineHeight: 1 }} aria-label="Close">×</button>
        </div>

        {template?.description && (
          <p style={{ margin: '0 0 16px', fontSize: 13.5, color: 'var(--sub)', lineHeight: 1.5 }}>{template.description}</p>
        )}

        <form onSubmit={submit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <label style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--sub)' }}>Goal name</span>
            <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="zc-focusbd" style={{ padding: '11px 12px', borderRadius: 10, border: '1px solid var(--chipbd)', background: 'var(--chip)', fontFamily: 'inherit', fontSize: 14, color: 'var(--txt)' }} />
          </label>

          <label style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--sub)' }}>Target amount</span>
            <input type="number" min="1" step="0.01" value={form.target_amount} onChange={(e) => setForm({ ...form, target_amount: e.target.value })} className="zc-focusbd" style={{ padding: '11px 12px', borderRadius: 10, border: '1px solid var(--chipbd)', background: 'var(--chip)', fontFamily: 'inherit', fontSize: 14, color: 'var(--txt)' }} />
            {template?.suggested_target_amount ? (
              <span style={{ fontSize: 11.5, color: 'var(--mut)' }}>Suggested: {fmt(template.suggested_target_amount)}</span>
            ) : null}
          </label>

          <label style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--sub)' }}>Already saved (optional)</span>
            <input type="number" min="0" step="0.01" value={form.saved_amount} onChange={(e) => setForm({ ...form, saved_amount: e.target.value })} className="zc-focusbd" style={{ padding: '11px 12px', borderRadius: 10, border: '1px solid var(--chipbd)', background: 'var(--chip)', fontFamily: 'inherit', fontSize: 14, color: 'var(--txt)' }} />
          </label>

          <label style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--sub)' }}>Target date (optional)</span>
            <input type="date" value={form.target_date} onChange={(e) => setForm({ ...form, target_date: e.target.value })} className="zc-focusbd" style={{ padding: '11px 12px', borderRadius: 10, border: '1px solid var(--chipbd)', background: 'var(--chip)', fontFamily: 'inherit', fontSize: 14, color: 'var(--txt)' }} />
          </label>

          {error && <div style={{ fontSize: 13, color: '#F2616B', fontWeight: 600 }}>{error}</div>}

          <button type="submit" disabled={loading} style={{ marginTop: 4, padding: '13px 16px', borderRadius: 11, border: 'none', background: 'linear-gradient(145deg,#16B8A6,#0E8C80)', color: '#fff', fontWeight: 700, fontSize: 14.5, cursor: loading ? 'wait' : 'pointer', opacity: loading ? 0.7 : 1 }}>
            {loading ? 'Creating…' : 'Create goal'}
          </button>
        </form>
      </div>
    </div>
  );
}
