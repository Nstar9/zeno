import { useEffect, useState } from 'react';
import toast from 'react-hot-toast';

import { accountAPI } from '../services/api';

/**
 * "Is Zeno Books right for your business?"
 *
 * Six plain questions, and an honest answer. When Books is not a fit, the
 * screen says exactly why and what still works -- a refusal a customer
 * recognises as true is better than a subscription that goes wrong. What the
 * data shows is mentioned as worth knowing, never as a reason to refuse.
 */

const COUNTRIES = [
  ['US', 'United States'], ['IN', 'India'], ['GB', 'United Kingdom'], ['CA', 'Canada'],
  ['AU', 'Australia'], ['DE', 'Germany'], ['XX', 'Somewhere else'],
];
const CURRENCIES = ['USD', 'INR', 'EUR', 'GBP', 'CAD', 'AUD'];
const HOME_CURRENCY = { US: 'USD', IN: 'INR', GB: 'GBP', CA: 'CAD', AU: 'AUD', DE: 'EUR' };

const field = {
  background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 8,
  padding: '8px 10px', color: 'var(--txt)', fontFamily: 'inherit', fontSize: 13, width: '100%', boxSizing: 'border-box',
};

function YesNo({ label, value, onChange }) {
  const option = (answer, text) => {
    const on = value === answer;
    return (
      <button type="button" role="radio" aria-checked={on} onClick={() => onChange(answer)}
        style={{ font: "600 12.5px 'Hanken Grotesk',system-ui,sans-serif", padding: '7px 14px', borderRadius: 8, cursor: 'pointer',
          color: on ? 'var(--accTxt)' : 'var(--txt)', background: on ? 'var(--accSoft)' : 'var(--chip)',
          border: `1px solid ${on ? 'var(--accBd)' : 'var(--chipbd)'}` }}>
        {text}
      </button>
    );
  };
  return (
    <div style={{ display: 'grid', gap: 6 }}>
      <span style={{ fontSize: 13, color: 'var(--txt)' }}>{label}</span>
      <div role="radiogroup" aria-label={label} style={{ display: 'flex', gap: 6 }}>
        {option(false, 'No')}
        {option(true, 'Yes')}
      </div>
    </div>
  );
}

const IN_STATES = [
  ['01', 'Jammu and Kashmir'], ['02', 'Himachal Pradesh'], ['03', 'Punjab'], ['04', 'Chandigarh'], ['05', 'Uttarakhand'],
  ['06', 'Haryana'], ['07', 'Delhi'], ['08', 'Rajasthan'], ['09', 'Uttar Pradesh'], ['10', 'Bihar'], ['11', 'Sikkim'],
  ['12', 'Arunachal Pradesh'], ['13', 'Nagaland'], ['14', 'Manipur'], ['15', 'Mizoram'], ['16', 'Tripura'], ['17', 'Meghalaya'],
  ['18', 'Assam'], ['19', 'West Bengal'], ['20', 'Jharkhand'], ['21', 'Odisha'], ['22', 'Chhattisgarh'], ['23', 'Madhya Pradesh'],
  ['24', 'Gujarat'], ['26', 'Dadra and Nagar Haveli and Daman and Diu'], ['27', 'Maharashtra'], ['29', 'Karnataka'], ['30', 'Goa'],
  ['31', 'Lakshadweep'], ['32', 'Kerala'], ['33', 'Tamil Nadu'], ['34', 'Puducherry'], ['35', 'Andaman and Nicobar Islands'],
  ['36', 'Telangana'], ['37', 'Andhra Pradesh'], ['38', 'Ladakh'], ['97', 'Other Territory'],
];

export default function BusinessProfileForm({ onStartBooks }) {
  const [fit, setFit] = useState(null);
  const [answers, setAnswers] = useState({
    entity_type: '', country: 'US', primary_currency: 'USD',
    has_employees: null, holds_inventory: null, multiple_currencies: null,
    nature: null, tax_registration: '',
    business_name: '', address: '', state_code: '', upi_id: '',
  });
  const [editing, setEditing] = useState(true);
  const [saving, setSaving] = useState(false);
  const [starting, setStarting] = useState(false);

  useEffect(() => {
    accountAPI.businessProfile().then(({ data }) => {
      setFit(data);
      if (data.profile) {
        setAnswers((a) => ({ ...a, ...data.profile }));
        setEditing(false);
      }
    }).catch(() => setFit(null));
  }, []);

  const set = (key) => (value) => setAnswers((a) => ({ ...a, [key]: value }));
  // Changing the country changes what the questions mean: the entity types on
  // offer, the rules, and the currency most businesses there use.
  const setCountry = (country) => setAnswers((a) => ({
    ...a, country, entity_type: '', nature: null, tax_registration: '',
    primary_currency: HOME_CURRENCY[country] || a.primary_currency,
  }));
  const isIndia = answers.country === 'IN';
  const entityTypes = fit?.entity_types_by_country?.[answers.country] || fit?.entity_types || [];
  const rules = fit?.rules_by_country?.[answers.country] || fit?.rules || [];
  const complete = answers.entity_type && answers.country && answers.primary_currency
    && [answers.has_employees, answers.holds_inventory, answers.multiple_currencies].every((v) => typeof v === 'boolean')
    && (!isIndia || answers.nature);

  const save = async () => {
    setSaving(true);
    try {
      const { data } = await accountAPI.saveBusinessProfile({
        ...answers,
        nature: isIndia ? answers.nature : null,
        tax_registration: answers.tax_registration?.trim() || null,
      });
      setFit(data);
      setEditing(false);
    } catch (err) {
      toast.error(err.response?.data?.message || 'Could not save your answers.');
    } finally {
      setSaving(false);
    }
  };

  const start = async () => {
    setStarting(true);
    try {
      await onStartBooks();
    } finally {
      setStarting(false);
    }
  };

  if (!fit) return null;

  return (
    <div style={{ textAlign: 'left', display: 'grid', gap: 14 }}>
      <div>
        <div style={{ fontWeight: 700, fontSize: 14.5, color: 'var(--txt)' }}>Is Zeno Books right for your business?</div>
        <ul style={{ margin: '8px 0 0', paddingLeft: 18, fontSize: 13, color: 'var(--sub)', lineHeight: 1.7 }}>
          {rules.map((rule) => <li key={rule}>{rule}</li>)}
        </ul>
      </div>

      {editing ? (
        <div style={{ display: 'grid', gap: 12 }}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(180px,1fr))', gap: 12 }}>
            <label style={{ display: 'grid', gap: 6, fontSize: 13, color: 'var(--txt)' }}>
              Where is it registered?
              <select value={answers.country} onChange={(e) => setCountry(e.target.value)} style={field}>
                {COUNTRIES.map(([code, name]) => <option key={code} value={code}>{name}</option>)}
              </select>
            </label>
            <label style={{ display: 'grid', gap: 6, fontSize: 13, color: 'var(--txt)' }}>
              Most of your money is in
              <select value={answers.primary_currency} onChange={(e) => set('primary_currency')(e.target.value)} style={field}>
                {CURRENCIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </label>
          </div>
          <label style={{ display: 'grid', gap: 6, fontSize: 13, color: 'var(--txt)' }}>
            How is your business set up?
            <select value={answers.entity_type} onChange={(e) => set('entity_type')(e.target.value)} style={field}>
              <option value="">Choose one</option>
              {entityTypes.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
            </select>
          </label>
          {isIndia && (
            <>
              <div style={{ display: 'grid', gap: 6 }}>
                <span style={{ fontSize: 13, color: 'var(--txt)' }}>What does your business do? This decides the presumptive tax scheme (44ADA or 44AD).</span>
                <div role="radiogroup" aria-label="What your business does" style={{ display: 'grid', gap: 6 }}>
                  {(fit.natures || []).map((n) => {
                    const on = answers.nature === n.value;
                    return (
                      <button key={n.value} type="button" role="radio" aria-checked={on} onClick={() => set('nature')(n.value)}
                        style={{ font: "600 12.5px 'Hanken Grotesk',system-ui,sans-serif", textAlign: 'left', padding: '8px 12px', borderRadius: 8, cursor: 'pointer',
                          color: on ? 'var(--accTxt)' : 'var(--txt)', background: on ? 'var(--accSoft)' : 'var(--chip)',
                          border: `1px solid ${on ? 'var(--accBd)' : 'var(--chipbd)'}` }}>
                        {n.label}
                      </button>
                    );
                  })}
                </div>
              </div>
              <label style={{ display: 'grid', gap: 6, fontSize: 13, color: 'var(--txt)' }}>
                GSTIN, if you are GST-registered (optional)
                <input value={answers.tax_registration || ''} onChange={(e) => set('tax_registration')(e.target.value)}
                  placeholder="27ABCDE1234F1Z5" maxLength={20} style={{ ...field, fontFamily: "'JetBrains Mono',monospace" }} />
              </label>
            </>
          )}
          <label style={{ display: 'grid', gap: 6, fontSize: 13, color: 'var(--txt)' }}>
            Business name, as it should appear on invoices (optional)
            <input value={answers.business_name || ''} onChange={(e) => set('business_name')(e.target.value)} placeholder="Your trading name" maxLength={255} style={field} />
          </label>
          <label style={{ display: 'grid', gap: 6, fontSize: 13, color: 'var(--txt)' }}>
            Address for invoices (optional)
            <textarea value={answers.address || ''} onChange={(e) => set('address')(e.target.value)} rows={2} maxLength={1000} style={field} />
          </label>
          {isIndia && (
            <>
              <label style={{ display: 'grid', gap: 6, fontSize: 13, color: 'var(--txt)' }}>
                State the business is registered in (decides CGST/SGST or IGST on your invoices)
                <select value={answers.state_code || ''} onChange={(e) => set('state_code')(e.target.value)} style={field}>
                  <option value="">From the GSTIN, or choose</option>
                  {IN_STATES.map(([code, name]) => <option key={code} value={code}>{code} · {name}</option>)}
                </select>
              </label>
              <label style={{ display: 'grid', gap: 6, fontSize: 13, color: 'var(--txt)' }}>
                UPI id for getting paid (optional — goes on your invoices as a QR)
                <input value={answers.upi_id || ''} onChange={(e) => set('upi_id')(e.target.value)} placeholder="name@bank" maxLength={100} style={{ ...field, fontFamily: "'JetBrains Mono',monospace" }} />
              </label>
            </>
          )}
          <YesNo label="Do you have employees on payroll?" value={answers.has_employees} onChange={set('has_employees')} />
          <YesNo label="Do you buy and hold stock to sell (inventory)?" value={answers.holds_inventory} onChange={set('holds_inventory')} />
          <YesNo label="Do you get paid or spend in more than one currency?" value={answers.multiple_currencies} onChange={set('multiple_currencies')} />
          <button type="button" onClick={save} disabled={!complete || saving}
            style={{ justifySelf: 'start', font: "700 13px 'Hanken Grotesk',system-ui,sans-serif", background: 'var(--acc)', color: 'var(--onAcc)', border: 'none', padding: '10px 16px', borderRadius: 9, cursor: !complete || saving ? 'not-allowed' : 'pointer', opacity: !complete || saving ? 0.55 : 1 }}>
            {saving ? 'Checking…' : 'Check'}
          </button>
        </div>
      ) : fit.eligible ? (
        <div style={{ background: 'rgba(31,157,107,.08)', border: '1px solid rgba(31,157,107,.3)', borderRadius: 10, padding: '12px 14px', display: 'grid', gap: 10 }}>
          <div style={{ fontSize: 13.5, color: 'var(--txt)', fontWeight: 600 }}>Zeno Books fits your business.</div>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center' }}>
            {onStartBooks && (
              <button type="button" onClick={start} disabled={starting}
                style={{ font: "700 13px 'Hanken Grotesk',system-ui,sans-serif", background: 'var(--acc)', color: 'var(--onAcc)', border: 'none', padding: '10px 16px', borderRadius: 9, cursor: 'pointer', opacity: starting ? 0.6 : 1 }}>
                {starting ? 'Opening checkout…' : 'Start Zeno Books'}
              </button>
            )}
            <button type="button" onClick={() => setEditing(true)} style={{ font: "600 12.5px 'Hanken Grotesk',system-ui,sans-serif", background: 'none', border: 'none', color: 'var(--accTxt)', cursor: 'pointer', padding: 0 }}>
              Change my answers
            </button>
          </div>
        </div>
      ) : (
        <div style={{ background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 10, padding: '12px 14px', display: 'grid', gap: 8 }}>
          <div style={{ fontSize: 13.5, color: 'var(--txt)', fontWeight: 600 }}>Zeno Books is not the right fit yet.</div>
          <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13, color: 'var(--sub)', lineHeight: 1.6 }}>
            {fit.reasons.map((r) => <li key={r.code}>{r.message}</li>)}
          </ul>
          <div style={{ fontSize: 13, color: 'var(--sub)', lineHeight: 1.6 }}>
            Zeno Tax still works for you: deductions, quarterly estimates, and a package for your accountant.
          </div>
          <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
            <a href="/pricing" style={{ font: "600 12.5px 'Hanken Grotesk',system-ui,sans-serif", color: 'var(--accTxt)' }}>See Zeno Tax</a>
            <button type="button" onClick={() => setEditing(true)} style={{ font: "600 12.5px 'Hanken Grotesk',system-ui,sans-serif", background: 'none', border: 'none', color: 'var(--accTxt)', cursor: 'pointer', padding: 0 }}>
              Change my answers
            </button>
          </div>
        </div>
      )}

      {fit.flags.length > 0 && (
        <div style={{ fontSize: 12.5, color: 'var(--sub)', lineHeight: 1.6 }}>
          <strong style={{ color: 'var(--txt)' }}>Worth knowing:</strong> {fit.flags.map((f) => f.message).join(' ')}
        </div>
      )}
    </div>
  );
}
