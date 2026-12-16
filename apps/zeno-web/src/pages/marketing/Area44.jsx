import { useState } from 'react';
import { Link } from 'react-router-dom';
import SeoHead from '../../components/SeoHead';
import MarketingLayout, { s } from '../../components/MarketingLayout';
import { earlyAccessAPI } from '../../services/api';
import { workEmailError } from '../../utils/workEmail';

export default function Area44() {
  const [form, setForm] = useState({ email: '', name: '', company: '' });
  const [status, setStatus] = useState('idle');
  const [msg, setMsg] = useState('');

  const submit = async (e) => {
    e.preventDefault();
    const emailErr = workEmailError(form.email);
    if (emailErr) {
      setStatus('error');
      setMsg(emailErr);
      return;
    }
    if (!form.company.trim()) {
      setStatus('error');
      setMsg('Company name is required for Area 44 early access.');
      return;
    }
    setStatus('loading');
    try {
      await earlyAccessAPI.signup({ ...form, source: 'area44-page' });
      setStatus('success');
    } catch (err) {
      setStatus('error');
      setMsg(err.response?.data?.message || 'Something went wrong — please try again.');
    }
  };

  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'SoftwareApplication',
    name: 'Area 44',
    applicationCategory: 'BusinessApplication',
    operatingSystem: 'Web',
    description: 'Unified fraud detection and AML investigation workspace for risk teams. Detection, cases, and evidence on one surface.',
    url: 'https://zeno.example.com/area44',
    offers: {
      '@type': 'Offer',
      price: '0',
      priceCurrency: 'USD',
      description: 'Early access waitlist',
    },
  };

  return (
    <MarketingLayout>
      <SeoHead
        title="Area 44 — Unified Fraud & AML Detection for Risk Teams | Zeno"
        description="Area 44 unifies fraud detection and AML investigation so risk teams decide with confidence. AI triage, case evidence, and audit-ready recommendations. Request early access."
        path="/area44"
        jsonLd={jsonLd}
      />

      <section style={s(`position:relative;overflow:hidden;background:#081A24;color:#9FB6BC;padding:72px 32px 100px;`)}>
        <div style={s(`max-width:1100px;margin:0 auto;position:relative;`)}>
          <div style={s(`display:inline-flex;align-items:center;gap:10px;flex-wrap:wrap;`)}>
            <span style={s(`display:inline-flex;align-items:center;gap:8px;background:rgba(94,234,212,.1);border:1px solid rgba(94,234,212,.26);color:#5EEAD4;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>
              Project Area 44
            </span>
            <span style={s(`background:rgba(224,138,60,.16);border:1px solid rgba(224,138,60,.36);color:#F0A861;font:600 10px 'JetBrains Mono',monospace;letter-spacing:.08em;padding:5px 10px;border-radius:999px;text-transform:uppercase;`)}>
              Building
            </span>
          </div>

          <h1 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(36px,5vw,60px);line-height:1.04;letter-spacing:-.025em;color:#F2F8F7;margin:22px 0 0;max-width:800px;`)}>
            Fraud &amp; AML, finally <span style={s(`color:#5EEAD4;`)}>unified.</span>
          </h1>
          <p style={s(`font-size:18px;line-height:1.6;color:#8FA8B0;max-width:560px;margin:20px 0 0;`)}>
            Area 44 brings detection and investigation onto one surface — for banks, fintechs, and compliance teams. B2B only: work email required to request access.
          </p>

          <div className="mkt-grid-2" style={s(`display:grid;grid-template-columns:1.1fr .9fr;gap:40px;margin-top:48px;align-items:start;`)}>
            <div style={s(`display:flex;flex-direction:column;gap:20px;`)}>
              {[
                { t: 'Detection & investigation, as one', d: 'Signals, cases, and evidence in a single workspace. No tool-hopping, no lost context.' },
                { t: 'The busywork, eliminated', d: 'AI triages alerts, gathers evidence, and drafts the case narrative — analysts focus on judgment.' },
                { t: 'Decisions you can defend', d: 'Every recommendation ships with evidence and a full audit trail, ready for regulators.' },
              ].map((x) => (
                <div key={x.t} style={s(`background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.08);border-radius:16px;padding:22px;`)}>
                  <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:20px;color:#EAF4F2;margin:0;`)}>{x.t}</h2>
                  <p style={s(`font-size:15px;line-height:1.55;color:#7E979E;margin:8px 0 0;`)}>{x.d}</p>
                </div>
              ))}
            </div>

            <div style={s(`background:linear-gradient(180deg,#0D2230,#091A22);border:1px solid rgba(94,234,212,.18);border-radius:22px;padding:32px;`)} id="early-access">
              {status === 'success' ? (
                <div style={s(`text-align:center;padding:20px 0;`)}>
                  <div style={s(`font-family:'Bricolage Grotesque';font-weight:800;font-size:24px;color:#EAF4F2;margin-bottom:10px;`)}>You're on the list.</div>
                  <p style={s(`font-size:15px;color:#7E979E;line-height:1.6;`)}>We'll reach out as Area 44 gets closer to launch.</p>
                </div>
              ) : (
                <>
                  <div style={s(`font:600 11px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;color:#5EEAD4;margin-bottom:12px;`)}>Early access</div>
                  <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:800;font-size:26px;color:#EAF4F2;margin:0 0 8px;`)}>Request early access</h2>
                  <p style={s(`font-size:14.5px;color:#7E979E;line-height:1.55;margin:0 0 24px;`)}>For business teams only. Use your work email — personal addresses (Gmail, Outlook, etc.) won't be accepted.</p>
                  <form onSubmit={submit} style={s(`display:flex;flex-direction:column;gap:14px;`)}>
                    <div>
                      <label style={s(`display:block;font-size:13px;font-weight:600;color:#9AB0B4;margin-bottom:6px;`)}>Work email *</label>
                      <input
                        type="email"
                        required
                        placeholder="you@company.com"
                        value={form.email}
                        onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
                        style={s(`width:100%;padding:11px 14px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);border-radius:10px;color:#EAF4F2;font-size:15px;outline:none;`)}
                      />
                    </div>
                    <div>
                      <label style={s(`display:block;font-size:13px;font-weight:600;color:#9AB0B4;margin-bottom:6px;`)}>Name</label>
                      <input
                        type="text"
                        placeholder="Jane Doe"
                        value={form.name}
                        onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
                        style={s(`width:100%;padding:11px 14px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);border-radius:10px;color:#EAF4F2;font-size:15px;outline:none;`)}
                      />
                    </div>
                    <div>
                      <label style={s(`display:block;font-size:13px;font-weight:600;color:#9AB0B4;margin-bottom:6px;`)}>Company *</label>
                      <input
                        type="text"
                        required
                        placeholder="Acme Financial"
                        value={form.company}
                        onChange={(e) => setForm((f) => ({ ...f, company: e.target.value }))}
                        style={s(`width:100%;padding:11px 14px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);border-radius:10px;color:#EAF4F2;font-size:15px;outline:none;`)}
                      />
                    </div>
                    {status === 'error' && (
                      <div style={s(`background:rgba(239,68,68,.1);border:1px solid rgba(239,68,68,.25);border-radius:10px;padding:11px 14px;font-size:13.5px;color:#F87171;`)}>{msg}</div>
                    )}
                    <button
                      type="submit"
                      disabled={status === 'loading'}
                      style={s(`margin-top:4px;background:#5EEAD4;color:#06222A;border:none;border-radius:12px;font-weight:700;font-size:15.5px;padding:13px 24px;cursor:pointer;opacity:${status === 'loading' ? '.7' : '1'};`)}
                    >
                      {status === 'loading' ? 'Submitting…' : 'Request early access'}
                    </button>
                  </form>
                </>
              )}
            </div>
          </div>

          <p style={s(`margin-top:48px;font-size:14px;color:#6C868D;`)}>
            Looking for expense tracking? <Link to="/" style={s(`color:#5EEAD4;font-weight:600;`)}>Zeno</Link> is live — AI receipts for freelancers and small teams.
          </p>
        </div>
      </section>
    </MarketingLayout>
  );
}
