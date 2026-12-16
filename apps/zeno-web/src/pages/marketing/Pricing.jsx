import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';
import SeoHead from '../../components/SeoHead';
import MarketingLayout, { s, accent } from '../../components/MarketingLayout';
import { FeatureMatrix } from './contentHelpers';
import {
  MARKETS,
  PLANS,
  ANNUAL_MONTHS_FREE,
  FEATURE_MATRIX,
  COMPETITOR_PRICING,
  PRICING_FAQ,
  PRICING_JSON_LD,
} from './pricingData';
import { billingAPI } from '../../services/api';
import { getToken } from '../../utils/auth';

const faqJsonLd = {
  '@context': 'https://schema.org',
  '@type': 'FAQPage',
  mainEntity: PRICING_FAQ.map(({ q, a }) => ({
    '@type': 'Question',
    name: q,
    acceptedAnswer: { '@type': 'Answer', text: a },
  })),
};

function PlanPrice({ plan, interval, market }) {
  const { symbol } = MARKETS[market];
  const prices = MARKETS[market].prices[plan.id] || { monthly: plan.monthly, annual: plan.annual };
  if (plan.monthly === 0) {
    return (
      <div style={s(`margin-top:12px;`)}>
        <div style={s(`font-size:13px;color:#748587;margin-bottom:2px;height:18px;`)} />
        <span style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:48px;color:#0C1E20;`)}>{symbol}0</span>
        <span style={s(`color:#748587;font-size:16px;margin-left:8px;`)}>forever</span>
        <div style={s(`font-size:13px;color:#748587;margin-top:6px;min-height:18px;`)} />
      </div>
    );
  }

  const annual = interval === 'annual';
  const perMonth = annual ? Math.round(prices.annual / 12) : prices.monthly;
  const money = (n) => `${symbol}${n.toLocaleString(market === 'IN' ? 'en-IN' : 'en-US')}`;

  return (
    <div style={s(`margin-top:12px;`)}>
      <div style={s(`font-size:13px;color:#748587;margin-bottom:2px;height:18px;`)}>
        {plan.priceFrom ? 'Starts at' : ''}
      </div>
      <span style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:48px;color:#0C1E20;`)}>
        {money(perMonth)}
      </span>
      <span style={s(`color:#748587;font-size:16px;margin-left:8px;`)}>/month</span>
      <div style={s(`font-size:13px;color:#748587;margin-top:6px;min-height:18px;`)}>
        {annual
          ? `${money(prices.annual)} billed yearly — ${ANNUAL_MONTHS_FREE} months free`
          : `or ${money(prices.annual)}/year and save ${ANNUAL_MONTHS_FREE} months`}
      </div>
    </div>
  );
}

export default function Pricing() {
  const navigate = useNavigate();
  const [interval, setInterval] = useState('annual');
  const [market, setMarket] = useState('US');
  const [loadingPlan, setLoadingPlan] = useState(null);

  const startCheckout = async (plan) => {
    if (plan.id === 'free') {
      navigate('/signup');
      return;
    }
    if (plan.id === 'books') {
      // Books starts with a few questions about the business, on the Books
      // page, so nobody pays for a service that does not fit them.
      navigate(getToken() ? '/books' : '/signup?plan=books');
      return;
    }
    if (!getToken()) {
      navigate(`/signup?plan=${plan.id}&interval=${interval}`);
      return;
    }

    setLoadingPlan(plan.id);
    try {
      const res = await billingAPI.checkout(plan.id, interval);
      if (res.data?.url) {
        window.location.href = res.data.url;
        return;
      }
      toast.error('Could not start checkout.');
    } catch (err) {
      const data = err.response?.data;
      if (data?.code === 'NOT_ELIGIBLE') {
        toast(data.message);
        navigate(data.next || '/books');
        return;
      }
      if (data?.code === 'USE_PORTAL') {
        toast(data.message);
        navigate('/settings');
        return;
      }
      toast.error(data?.message || 'Checkout unavailable — please try again.');
    } finally {
      setLoadingPlan(null);
    }
  };

  return (
    <MarketingLayout>
      <SeoHead
        title="Zeno Pricing — Free forever, Zeno Tax at $29/mo"
        description="Unlimited AI receipt scanning, free forever. Zeno Tax at $29/mo finds your Schedule C deductions, estimates what you owe each quarter, and hands your accountant a package they can file from. Zeno Books adds a reviewed monthly close."
        path="/pricing"
        jsonLd={[PRICING_JSON_LD, faqJsonLd]}
      />

      <section style={s(`padding:48px 32px 100px;max-width:1120px;margin:0 auto;`)}>
        <div style={s(`text-align:center;max-width:680px;margin:0 auto;`)}>
          <div style={s(`display:inline-flex;align-items:center;gap:8px;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);color:#0A6B62;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>
            Pricing
          </div>
          <h1 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(36px,5vw,56px);line-height:1.05;letter-spacing:-.025em;color:#0C1E20;margin:20px 0 0;`)}>
            Clean books and tax clarity. Not another receipt app.
          </h1>
          <p style={s(`font-size:18px;line-height:1.55;color:#46595B;margin:18px 0 0;`)}>
            Capturing your financial evidence is free. You pay when you want Zeno
            to review it for potential deductions, estimate what to set aside for
            tax, reconcile your books, and hand your accountant a package they can
            work from.
          </p>
        </div>

        <div style={s(`display:flex;justify-content:center;gap:12px;flex-wrap:wrap;margin-top:32px;`)}>
          <div style={s(`display:inline-flex;background:#F3F7F6;border:1px solid rgba(12,30,32,.08);border-radius:999px;padding:4px;`)}>
            {Object.entries(MARKETS).map(([code, m]) => (
              <button
                key={code}
                type="button"
                onClick={() => setMarket(code)}
                aria-pressed={market === code}
                style={s(`border:none;cursor:pointer;font:600 14px/1 'Hanken Grotesk',system-ui,sans-serif;padding:10px 18px;border-radius:999px;background:${market === code ? '#fff' : 'transparent'};color:${market === code ? '#0C1E20' : '#5A6C6E'};box-shadow:${market === code ? '0 1px 3px rgba(12,30,32,.12)' : 'none'};`)}
              >
                {m.label}
              </button>
            ))}
          </div>
          <div style={s(`display:inline-flex;background:#F3F7F6;border:1px solid rgba(12,30,32,.08);border-radius:999px;padding:4px;`)}>
            {[
              { id: 'monthly', label: 'Monthly' },
              { id: 'annual', label: `Yearly — ${ANNUAL_MONTHS_FREE} months free` },
            ].map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => setInterval(opt.id)}
                aria-pressed={interval === opt.id}
                style={s(`border:none;cursor:pointer;font:600 14px/1 'Hanken Grotesk',system-ui,sans-serif;padding:10px 18px;border-radius:999px;background:${interval === opt.id ? '#fff' : 'transparent'};color:${interval === opt.id ? '#0C1E20' : '#5A6C6E'};box-shadow:${interval === opt.id ? '0 1px 3px rgba(12,30,32,.12)' : 'none'};`)}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        <div
          className="mkt-grid-3"
          style={s(`display:grid;grid-template-columns:repeat(3,1fr);gap:22px;margin-top:36px;align-items:start;`)}
        >
          {PLANS.map((plan) => (
            <div
              key={plan.id}
              style={s(`background:#fff;border:${plan.popular ? `2px solid ${accent}` : '1px solid rgba(12,30,32,.08)'};border-radius:22px;padding:32px;position:relative;${plan.popular ? 'box-shadow:0 24px 48px -28px rgba(14,140,128,.35);' : ''}`)}
            >
              {plan.popular && (
                <span style={s(`position:absolute;top:-12px;left:26px;background:${accent};color:#fff;font:600 11px 'JetBrains Mono',monospace;letter-spacing:.08em;padding:5px 12px;border-radius:999px;text-transform:uppercase;`)}>
                  Most popular
                </span>
              )}
              <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:8px 0 0;`)}>
                {plan.name}
              </h2>
              <PlanPrice plan={plan} interval={interval} market={market} />
              <p style={s(`font-size:15px;color:#5A6C6E;margin:14px 0 0;line-height:1.5;min-height:46px;`)}>
                {plan.tagline}
              </p>

              <button
                type="button"
                onClick={() => startCheckout(plan)}
                disabled={loadingPlan === plan.id}
                style={s(`display:flex;justify-content:center;width:100%;margin-top:24px;background:${plan.popular ? accent : '#fff'};color:${plan.popular ? '#fff' : '#0C1E20'};border:${plan.popular ? 'none' : '1px solid rgba(12,30,32,.12)'};font-weight:${plan.popular ? '700' : '600'};font-size:16px;padding:14px 24px;border-radius:13px;cursor:pointer;opacity:${loadingPlan === plan.id ? '.7' : '1'};`)}
              >
                {loadingPlan === plan.id ? 'Redirecting…' : plan.cta}
              </button>

              {plan.headline && (
                <p style={s(`font:600 13px 'JetBrains Mono',monospace;letter-spacing:.04em;color:#748587;margin:24px 0 0;text-transform:uppercase;`)}>
                  {plan.headline}
                </p>
              )}
              <ul style={s(`list-style:none;padding:0;margin:${plan.headline ? '14px' : '24px'} 0 0;display:flex;flex-direction:column;gap:11px;`)}>
                {plan.features.map((item) => (
                  <li key={item} style={s(`display:flex;gap:10px;align-items:flex-start;font-size:15px;color:#2C3E40;line-height:1.45;`)}>
                    <span style={s(`color:${accent};font-weight:700;`)}>✓</span>
                    {item}
                  </li>
                ))}
              </ul>
              {plan.note && (
                <p style={s(`font-size:12.5px;line-height:1.5;color:#8A9A9C;margin:16px 0 0;padding-top:14px;border-top:1px solid rgba(12,30,32,.07);`)}>
                  {plan.note}
                </p>
              )}
            </div>
          ))}
        </div>

        <p style={s(`text-align:center;font-size:14px;color:#748587;margin:26px 0 0;`)}>
          Already on the original $8 Pro plan? You keep every Zeno Tax feature at
          $8/mo, for as long as you stay subscribed. We are not re-pricing anyone
          who believed early.
        </p>

        <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:28px;color:#0C1E20;margin:64px 0 0;text-align:center;`)}>
          Full feature comparison
        </h2>
        <FeatureMatrix rows={FEATURE_MATRIX} />

        <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:28px;color:#0C1E20;margin:64px 0 0;text-align:center;`)}>
          What this normally costs
        </h2>
        <p style={s(`text-align:center;font-size:14px;color:#748587;margin:10px 0 0;`)}>
          Approximate public pricing — see <Link to="/compare" style={s(`color:${accent};font-weight:600;`)}>all comparisons</Link> for details.
        </p>
        <div style={s(`margin-top:24px;overflow-x:auto;border:1px solid rgba(12,30,32,.08);border-radius:14px;`)}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 15, minWidth: 560 }}>
            <thead>
              <tr style={{ background: '#F3F7F6' }}>
                <th style={{ textAlign: 'left', padding: '14px 16px', color: '#0C1E20' }}>Option</th>
                <th style={{ textAlign: 'left', padding: '14px 16px', color: '#0C1E20' }}>Free tier</th>
                <th style={{ textAlign: 'left', padding: '14px 16px', color: '#0C1E20' }}>Paid</th>
                <th style={{ textAlign: 'left', padding: '14px 16px', color: '#46595B' }}>Best for</th>
              </tr>
            </thead>
            <tbody>
              {COMPETITOR_PRICING.map((row) => (
                <tr key={row.name} style={{ borderTop: '1px solid rgba(12,30,32,.07)', background: row.highlight ? 'rgba(14,140,128,.04)' : undefined }}>
                  <td style={{ padding: '12px 16px', fontWeight: row.highlight ? 700 : 600, color: row.highlight ? accent : '#0C1E20' }}>{row.name}</td>
                  <td style={{ padding: '12px 16px', color: '#2C3E40' }}>{row.free}</td>
                  <td style={{ padding: '12px 16px', color: '#2C3E40' }}>{row.paid}</td>
                  <td style={{ padding: '12px 16px', color: '#5A6C6E' }}>{row.bestFor}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:28px;color:#0C1E20;margin:64px 0 0;text-align:center;`)}>
          Pricing FAQ
        </h2>
        <div style={s(`display:flex;flex-direction:column;gap:12px;margin-top:28px;max-width:720px;margin-inline:auto;`)}>
          {PRICING_FAQ.map(({ q, a }) => (
            <details key={q} style={s(`background:#fff;border:1px solid rgba(12,30,32,.08);border-radius:14px;padding:18px 20px;`)}>
              <summary style={s(`display:flex;align-items:center;justify-content:space-between;cursor:pointer;list-style:none;font-weight:700;font-size:16px;color:#0C1E20;`)}>{q}</summary>
              <p style={s(`font-size:15px;line-height:1.6;color:#5A6C6E;margin:13px 0 0;`)}>
                {q === 'Do you offer refunds?' ? (
                  <>Yes — 7-day money-back guarantee on your first payment. See our <Link to="/refunds" style={s(`color:${accent};font-weight:600;`)}>refund policy</Link>.</>
                ) : a}
              </p>
            </details>
          ))}
        </div>

        <p style={s(`text-align:center;margin-top:48px;font-size:13px;color:#8A9A9C;max-width:640px;margin-inline:auto;line-height:1.6;`)}>
          Zeno identifies potential deductions and estimated set-asides from your
          own records, at a disclosed rate, mapped to Schedule C. These are
          estimates for planning — not tax advice, and not a substitute for a
          qualified tax professional. Confirm before filing.
        </p>
      </section>
    </MarketingLayout>
  );
}
