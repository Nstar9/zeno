import { Link } from 'react-router-dom';
import SeoHead from '../../components/SeoHead';
import MarketingLayout, { s, accent } from '../../components/MarketingLayout';

const WHO = [
  'Freelancers, consultants, and creators',
  'Small agency owners (design, dev, marketing)',
  'Solo practitioners — lawyers, therapists, coaches',
  'Side-hustle founders',
  'Retail & service shops where the owner runs the books',
];

const FEATURES = [
  { t: 'AI receipt scanning', d: 'Photo, PDF, or email — vendor, amount, date, and category in seconds.' },
  { t: 'Bank sync & catch', d: 'Connect via Plaid and flag card charges missing receipts.' },
  { t: 'Ask Zeno', d: '"How much can I spend on vacation?" Answers from your real books, not guesses.' },
  { t: 'Tax-ready exports', d: 'Excel, CSV, or PDF with Schedule C summary — hand your accountant a clean package.' },
  { t: 'Budgets & alerts', d: 'Set category limits — nudges at 80%, 90%, and 100%.' },
  { t: 'Cash-flow planning', d: 'See monthly burn, tax reserve suggestions, and what you can afford — grounded in connected accounts.' },
];

export default function ForSmallBusiness() {
  return (
    <MarketingLayout>
      <SeoHead
        title="Zeno for small businesses — books, tax and a reviewed monthly close"
        description="An AI finance team for small businesses. Zeno reads receipts, matches bank charges, finds deductions and what to set aside for tax, and closes your month with a reviewer's sign-off. Free plan with AI scanning included."
        path="/for/small-business"
      />

      <section style={s(`padding:48px 32px 40px;max-width:1100px;margin:0 auto;`)}>
        <div style={s(`max-width:760px;`)}>
          <div style={s(`display:inline-flex;align-items:center;gap:8px;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);color:#0A6B62;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>
            For small business
          </div>
          <h1 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(36px,5vw,58px);line-height:1.05;letter-spacing:-.025em;color:#0C1E20;margin:20px 0 0;`)}>
            An AI finance team for small businesses.
          </h1>
          <p style={s(`font-size:18px;line-height:1.6;color:#46595B;margin:20px 0 0;`)}>
            Built for teams up to ~10 people who run their own books. Zeno scans receipts, flags missed expenses, and answers your money questions in plain English — tax-ready, always.
          </p>
          <Link to="/signup" style={s(`display:inline-flex;margin-top:28px;background:${accent};color:#fff;text-decoration:none;font-weight:700;font-size:16px;padding:14px 26px;border-radius:13px;`)}>
            Start free — 2-minute setup
          </Link>
        </div>
      </section>

      <section style={s(`padding:40px 32px;max-width:1100px;margin:0 auto;`)}>
        <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(28px,3.5vw,40px);color:#0C1E20;margin:0;`)}>Who Zeno is built for</h2>
        <ul style={s(`margin:24px 0 0;padding:0;list-style:none;display:flex;flex-direction:column;gap:12px;max-width:640px;`)}>
          {WHO.map((item) => (
            <li key={item} style={s(`display:flex;align-items:flex-start;gap:12px;font-size:16px;line-height:1.5;color:#46595B;`)}>
              <span style={s(`width:22px;height:22px;border-radius:7px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;margin-top:1px;color:${accent};`)}>
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg>
              </span>
              {item}
            </li>
          ))}
        </ul>
        <p style={s(`font-size:15px;line-height:1.55;color:#748587;margin:24px 0 0;max-width:640px;`)}>
          Not built for corporate approval workflows or full invoicing/payroll — that&apos;s Expensify and QuickBooks territory. Zeno owns the receipt-to-books layer.
        </p>
      </section>

      <section style={s(`padding:40px 32px;max-width:1100px;margin:0 auto;`)}>
        <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(28px,3.5vw,40px);color:#0C1E20;margin:0;`)}>Everything in one toolkit</h2>
        <div className="mkt-grid-2" style={s(`display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:28px;`)}>
          {FEATURES.map((x) => (
            <div key={x.t} style={s(`background:#fff;border:1px solid rgba(12,30,32,.08);border-radius:18px;padding:26px;`)}>
              <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:20px;color:#0C1E20;margin:0;`)}>{x.t}</h3>
              <p style={s(`font-size:15px;line-height:1.55;color:#5A6C6E;margin:12px 0 0;`)}>{x.d}</p>
            </div>
          ))}
        </div>
      </section>

      <section style={s(`padding:40px 32px 80px;max-width:900px;margin:0 auto;`)}>
        <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(28px,3.5vw,40px);color:#0C1E20;margin:0;`)}>Ask your money anything</h2>
        <p style={s(`font-size:17px;line-height:1.6;color:#46595B;margin:18px 0 0;`)}>
          Connect your bank and receipts, then ask Zeno questions like &ldquo;How much can I spend on vacation?&rdquo;, &ldquo;How much should I set aside for quarterly taxes?&rdquo;, or &ldquo;What&apos;s my average monthly burn?&rdquo; — answers come from your data, not generic advice.
        </p>
        <div style={s(`display:flex;flex-wrap:wrap;gap:10px;margin-top:24px;`)}>
          {[
            'How much can I spend on vacation?',
            'How much should I set aside for taxes?',
            "What's my average monthly burn?",
            'Can I afford a $3,000 purchase this month?',
          ].map((q) => (
            <span key={q} style={s(`font-size:13px;font-weight:600;color:#0A6B62;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);padding:8px 14px;border-radius:999px;`)}>{q}</span>
          ))}
        </div>
        <div style={s(`margin-top:36px;background:linear-gradient(135deg,#0E8C80,#0A6B62);border-radius:24px;padding:40px;text-align:center;`)}>
          <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:28px;color:#fff;margin:0;`)}>Make expenses the easiest part of running your business</h3>
          <p style={s(`color:rgba(255,255,255,.85);margin:14px 0 0;font-size:16px;`)}>No credit card. Free plan — AI scanning included.</p>
          <Link to="/signup" style={s(`display:inline-flex;margin-top:24px;background:#fff;color:#0A6B62;text-decoration:none;font-weight:700;font-size:16px;padding:14px 28px;border-radius:13px;`)}>Get started free</Link>
        </div>
      </section>
    </MarketingLayout>
  );
}
