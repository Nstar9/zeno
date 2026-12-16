import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';

import { goalsAPI } from '../services/api';
import AddGoalModal from '../components/AddGoalModal';
import { usePreferences } from '../contexts/PreferencesContext';
import { formatCurrency as formatCurrencyUtil } from '../utils/formatters';
import { PageHeader, PrimaryButton, Icon, ScreenWrap } from '../components/console/ui';
import { ICONS } from '../constants/consoleIcons';

function formatDate(iso) {
  if (!iso) return null;
  try {
    return new Date(`${iso}T12:00:00`).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
  } catch {
    return iso;
  }
}

export default function Goals() {
  const { preferences } = usePreferences();
  const fmt = (a) => formatCurrencyUtil(a, preferences.currency);

  const [goals, setGoals] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalTemplate, setModalTemplate] = useState(null);
  const [showCustomModal, setShowCustomModal] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [gRes, tRes] = await Promise.all([goalsAPI.getAll(), goalsAPI.templates()]);
      setGoals(Array.isArray(gRes.data) ? gRes.data : []);
      setTemplates(tRes.data?.templates || []);
    } catch (e) {
      console.error('Error loading goals:', e);
      toast.error('Could not load goals');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadData(); }, [loadData]);

  const deleteGoal = async (id) => {
    if (!window.confirm('Delete this goal?')) return;
    try {
      await goalsAPI.delete(id);
      await loadData();
    } catch {
      toast.error('Failed to delete goal');
    }
  };

  const addSaved = async (goal) => {
    const raw = window.prompt(`Add to "${goal.name}" saved amount (${preferences.currency}):`, '100');
    if (raw === null) return;
    const add = parseFloat(raw);
    if (Number.isNaN(add) || add <= 0) {
      toast.error('Enter a positive amount');
      return;
    }
    try {
      await goalsAPI.update(goal.id, { saved_amount: goal.saved_amount + add });
      await loadData();
      toast.success('Saved amount updated');
    } catch {
      toast.error('Could not update goal');
    }
  };

  const projectionLine = (g) => {
    if (g.progress_percent >= 100) return 'Goal reached';
    if (g.months_to_target != null && g.projected_completion_date) {
      const onTrack = g.on_track_for_target_date;
      const trackNote = g.target_date
        ? (onTrack === true ? ' — on track for your target date' : onTrack === false ? ' — may miss your target date' : '')
        : '';
      return `At ~${fmt(g.monthly_surplus_estimate)}/mo surplus, projected ${formatDate(g.projected_completion_date)}${trackNote}`;
    }
    if (g.monthly_surplus_estimate <= 0) {
      return 'Connect your bank to see a projection from cash flow';
    }
    return 'Projection unavailable — add bank data or update saved amount';
  };

  return (
    <ScreenWrap>
      <PageHeader
        title="Goals"
        subtitle="Vacation, tax reserve, emergency fund — track progress from your real cash flow."
        right={(
          <PrimaryButton onClick={() => setShowCustomModal(true)}>
            <Icon path={ICONS.plus} size={13} width={2.4} />
            New goal
          </PrimaryButton>
        )}
      />

      {loading ? (
        <div style={{ marginTop: 22, fontSize: 13, color: 'var(--sub)' }}>Loading…</div>
      ) : (
        <>
          {goals.length === 0 && (
            <div style={{ border: '1px dashed var(--chipbd)', borderRadius: 16, padding: '36px 24px', marginTop: 22, textAlign: 'center' }}>
              <div style={{ width: 44, height: 44, borderRadius: 12, background: 'var(--accSoft)', border: '1px solid var(--accBd)', display: 'inline-flex', alignItems: 'center', justifyContent: 'center' }}>
                <Icon path={ICONS.goal} size={20} stroke="var(--accTxt)" />
              </div>
              <div style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: 19, color: 'var(--hd)', marginTop: 14 }}>No goals yet</div>
              <p style={{ fontSize: 13.5, color: 'var(--sub)', maxWidth: 420, margin: '8px auto 0' }}>Pick a template to start — Zeno projects completion from your bank surplus.</p>
            </div>
          )}

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginTop: goals.length ? 22 : 18 }}>
            {templates.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setModalTemplate(t)}
                className="zc-hoverbd"
                style={{ display: 'inline-flex', flexDirection: 'column', alignItems: 'flex-start', gap: 4, background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 12, padding: '12px 14px', cursor: 'pointer', fontFamily: 'inherit', textAlign: 'left', minWidth: 160 }}
              >
                <span style={{ fontWeight: 700, fontSize: 13.5, color: 'var(--txt)' }}>{t.label}</span>
                {t.suggested_target_amount ? (
                  <span style={{ fontSize: 11.5, color: 'var(--mut)' }}>Suggested {fmt(t.suggested_target_amount)}</span>
                ) : (
                  <span style={{ fontSize: 11.5, color: 'var(--mut)' }}>Set your target</span>
                )}
              </button>
            ))}
          </div>

          {goals.length > 0 && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill,minmax(300px,1fr))', gap: 14, marginTop: 24 }}>
              {goals.map((g) => {
                const pct = Math.min(g.progress_percent || 0, 100);
                const done = pct >= 100;
                return (
                  <div key={g.id} style={{ background: 'var(--card)', border: '1px solid var(--cardbd)', borderRadius: 14, padding: '16px 18px' }}>
                    <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 10 }}>
                      <div>
                        <div style={{ fontWeight: 700, fontSize: 15, color: 'var(--txt)' }}>{g.name}</div>
                        {g.target_date && (
                          <div style={{ fontSize: 11.5, color: 'var(--mut)', marginTop: 4 }}>Target {formatDate(g.target_date)}</div>
                        )}
                      </div>
                      <button type="button" onClick={() => deleteGoal(g.id)} title="Delete" style={{ background: 'none', border: 'none', color: 'var(--mut)', cursor: 'pointer', padding: 2 }}>
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14" /></svg>
                      </button>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', marginTop: 14 }}>
                      <span style={{ font: "700 16px 'JetBrains Mono',monospace", color: 'var(--hd)' }}>{fmt(g.saved_amount)}</span>
                      <span style={{ font: "500 11.5px 'JetBrains Mono',monospace", color: 'var(--mut)' }}>of {fmt(g.target_amount)}</span>
                    </div>

                    <div style={{ height: 7, borderRadius: 4, background: 'var(--line)', marginTop: 10, overflow: 'hidden' }}>
                      <div style={{ height: '100%', borderRadius: 4, background: done ? '#1F9D6B' : 'var(--acc)', width: `${pct}%`, transition: 'width .3s ease' }} />
                    </div>

                    <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 10, lineHeight: 1.45 }}>{projectionLine(g)}</div>

                    {!done && (
                      <button type="button" onClick={() => addSaved(g)} className="zc-hoverbd" style={{ marginTop: 12, fontWeight: 600, fontSize: 12, color: 'var(--accTxt)', background: 'var(--accSoft)', border: '1px solid var(--accBd)', borderRadius: 9, padding: '7px 12px', cursor: 'pointer', fontFamily: 'inherit' }}>
                        + Add to saved
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          <div style={{ marginTop: 32, padding: '16px 18px', borderRadius: 14, background: 'var(--chip)', border: '1px solid var(--chipbd)' }}>
            <div style={{ fontWeight: 700, fontSize: 14, color: 'var(--txt)' }}>Ask Zeno about your goals</div>
            <p style={{ fontSize: 13, color: 'var(--sub)', margin: '6px 0 12px', lineHeight: 1.5 }}>
              Try &ldquo;When will I reach my vacation goal?&rdquo; or &ldquo;How much should I set aside for taxes?&rdquo;
            </p>
            <Link to="/ask" style={{ fontWeight: 600, fontSize: 13, color: 'var(--accTxt)', textDecoration: 'none' }}>Open Ask Zeno →</Link>
          </div>
        </>
      )}

      {modalTemplate && (
        <AddGoalModal
          template={modalTemplate}
          onClose={() => setModalTemplate(null)}
          onSuccess={loadData}
        />
      )}
      {showCustomModal && (
        <AddGoalModal
          onClose={() => setShowCustomModal(false)}
          onSuccess={loadData}
        />
      )}
    </ScreenWrap>
  );
}
