import { Link } from 'react-router-dom';
import SeoHead from '../../components/SeoHead';
import MarketingLayout, { s, accent } from '../../components/MarketingLayout';

const PILLARS = [
  {
    t: 'Capture every receipt',
    d: 'Snap a photo, upload a PDF, or forward an invoice by email. AI extracts vendor, amount, date, and category in seconds.',
  },
  {
    t: 'Catch what you miss',
    d: 'Bank sync flags card charges without documentation. Duplicate detection and missing-receipt alerts keep books audit-ready.',
  },
  {
    t: 'Plan from real numbers',
    d: 'Budgets, savings goals, cash runway, and Ask Zeno — planning answers grounded in your actual expenses, not spreadsheets.',
  },
  {
    t: 'Export tax-ready',
    d: 'Excel, CSV, or PDF with Schedule C-friendly categories. Hand your accountant clean data, not a camera roll.',
  },
];

const WHO = [
  'Freelancers, consultants, and creators',
  'Small agency owners and solo practitioners',
  'Side-hustle founders running their own books',
  'Teams up to ~10 people without a full-time bookkeeper',
];

export default function PublicAbout() {
  return (
    <MarketingLayout>
      <SeoHead
        title="About Zeno — an AI finance team for independent businesses"
        description="Zeno is an AI finance team for independent businesses: the books, the tax and the monthly close, with a person signing off. Built by founder Niraj Patil — receipt scanning, bank sync, budgets, and tax-ready exports."
        path="/about"
      />

      <section style={s(`padding:48px 32px 40px;max-width:900px;margin:0 auto;`)}>
        <div style={s(`display:inline-flex;align-items:center;gap:8px;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);color:#0A6B62;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>
          About Zeno
        </div>
        <h1 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(36px,5vw,56px);line-height:1.05;letter-spacing:-.025em;color:#0C1E20;margin:20px 0 0;`)}>
          Get zen about spending.
        </h1>
        <p style={s(`font-size:18px;line-height:1.6;color:#46595B;margin:20px 0 0;max-width:640px;`)}>
          Zeno is an AI finance team for independent businesses that run their own books. We scan receipts, flag missed expenses, and answer your money questions in plain English — tax-ready, always — without QuickBooks complexity or corporate expense software.
        </p>
        <div style={s(`display:flex;flex-wrap:wrap;gap:12px;margin-top:28px;`)}>
          <Link to="/signup" style={s(`display:inline-flex;align-items:center;background:${accent};color:#fff;text-decoration:none;font-weight:700;font-size:16px;padding:14px 28px;border-radius:13px;`)}>
            Start free
          </Link>
          <Link to="/pricing" style={s(`display:inline-flex;align-items:center;color:${accent};text-decoration:none;font-weight:600;font-size:16px;padding:14px 20px;border:1.5px solid rgba(14,140,128,.35);border-radius:13px;`)}>
            See pricing
          </Link>
        </div>
      </section>

      <section style={s(`padding:40px 32px;max-width:900px;margin:0 auto;`)}>
        <div style={s(`background:linear-gradient(135deg,#0E8C80,#0A6B62);border-radius:24px;padding:36px;color:#fff;`)}>
          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:28px;margin:0;`)}>Why Zeno exists</h2>
          <p style={s(`font-size:16px;line-height:1.65;margin:16px 0 0;opacity:.92;max-width:620px;`)}>
            Most small operators do not need a full accounting suite on day one. They need receipts captured the moment they spend, categories that make sense at tax time, and a clear answer to &ldquo;how much can I actually spend?&rdquo; Zeno is built for that layer — receipt-first, copilot-second — so your books stay complete without eating your weekends.
          </p>
        </div>
      </section>

      <section style={s(`padding:0 32px 40px;max-width:900px;margin:0 auto;`)}>
        <div style={s(`background:linear-gradient(135deg,#0E8C80,#0A6B62);border-radius:24px;padding:36px;color:#fff;`)}>
          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:28px;margin:0;`)}>Meet the founder</h2>
          <p style={s(`font-size:20px;font-weight:600;margin:12px 0 0;opacity:.95;`)}>Niraj Patil</p>
          <p style={s(`font-size:16px;line-height:1.65;margin:16px 0 0;opacity:.9;max-width:580px;`)}>
            I built Zeno because tracking receipts shouldn&apos;t take a weekend every quarter. As a solo builder, I ship fast and listen closely — early user feedback directly shapes what we build next. Zeno is actively growing; if something feels off, tell me.
          </p>
          <div style={s(`display:flex;flex-wrap:wrap;gap:12px;margin-top:24px;`)}>
            <a href="mailto:support@zeno.example.com" style={s(`display:inline-flex;padding:12px 20px;background:rgba(255,255,255,.18);color:#fff;text-decoration:none;font-weight:600;border-radius:12px;`)}>Email me</a>
            <a href="https://www.linkedin.com/in/nirajpatil01/" target="_blank" rel="noopener noreferrer" style={s(`display:inline-flex;padding:12px 20px;border:1.5px solid rgba(255,255,255,.45);color:#fff;text-decoration:none;font-weight:600;border-radius:12px;`)}>LinkedIn</a>
          </div>
        </div>
      </section>

      <section style={s(`padding:40px 32px;max-width:900px;margin:0 auto;`)}>
        <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(26px,3vw,36px);color:#0C1E20;margin:0;`)}>What Zeno does</h2>
        <div className="mkt-grid-2" style={s(`display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:28px;`)}>
          {PILLARS.map((x) => (
            <div key={x.t} style={s(`background:#fff;border:1px solid rgba(12,30,32,.08);border-radius:18px;padding:28px;`)}>
              <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:20px;color:#0C1E20;margin:0;`)}>{x.t}</h3>
              <p style={s(`font-size:15px;line-height:1.6;color:#5A6C6E;margin:12px 0 0;`)}>{x.d}</p>
            </div>
          ))}
        </div>
        <p style={s(`margin-top:24px;font-size:15px;line-height:1.55;color:#748587;`)}>
          Explore features:{' '}
          <Link to="/features/ai-receipt-scanning" style={s(`color:${accent};font-weight:600;`)}>AI receipt scanning</Link>
          {' · '}
          <Link to="/for/small-business" style={s(`color:${accent};font-weight:600;`)}>For small business</Link>
          {' · '}
          <Link to="/blog/cash-flow-copilot-guide" style={s(`color:${accent};font-weight:600;`)}>Cash-flow copilot guide</Link>
        </p>
      </section>

      <section style={s(`padding:40px 32px;max-width:900px;margin:0 auto;`)}>
        <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(26px,3vw,36px);color:#0C1E20;margin:0;`)}>Who it&apos;s for</h2>
        <ul style={s(`margin:24px 0 0;padding:0;list-style:none;display:flex;flex-direction:column;gap:12px;max-width:560px;`)}>
          {WHO.map((item) => (
            <li key={item} style={s(`display:flex;align-items:flex-start;gap:12px;font-size:16px;line-height:1.5;color:#46595B;`)}>
              <span style={s(`width:22px;height:22px;border-radius:7px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;margin-top:1px;color:${accent};`)}>
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg>
              </span>
              {item}
            </li>
          ))}
        </ul>
        <p style={s(`font-size:15px;line-height:1.55;color:#748587;margin:20px 0 0;max-width:560px;`)}>
          Not built for corporate approval chains or full invoicing/payroll — that&apos;s Expensify and QuickBooks territory. Zeno owns the receipt-to-books layer.
        </p>
      </section>

      <section style={s(`padding:40px 32px;max-width:900px;margin:0 auto;`)}>
        <div className="mkt-grid-2" style={s(`display:grid;grid-template-columns:1fr 1fr;gap:20px;`)}>
          <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.08);border-radius:18px;padding:28px;`)}>
            <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:20px;color:#0C1E20;margin:0;`)}>Simple pricing</h3>
            <p style={s(`font-size:15px;line-height:1.6;color:#5A6C6E;margin:12px 0 0;`)}>
              <strong style={s(`color:#0C1E20;`)}>Free</strong> — unlimited receipt scanning, budgets, savings goals, and cash runway.
              <br /><br />
              <strong style={s(`color:#0C1E20;`)}>Zeno Tax — $29/mo</strong> — Schedule C deduction finder, quarterly tax estimates, bank sync, email forwarding, Ask Zeno, and the accountant package.
            </p>
            <Link to="/pricing" style={s(`display:inline-flex;margin-top:16px;color:${accent};font-weight:600;font-size:15px;text-decoration:none;`)}>
              Full pricing details →
            </Link>
          </div>
          <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.08);border-radius:18px;padding:28px;`)}>
            <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:20px;color:#0C1E20;margin:0;`)}>Also from Zeno</h3>
            <p style={s(`font-size:15px;line-height:1.6;color:#5A6C6E;margin:12px 0 0;`)}>
              <Link to="/area44" style={s(`color:${accent};font-weight:600;text-decoration:none;`)}>Area 44</Link> — unified fraud and AML detection for risk teams. Same brand, separate product for B2B compliance teams.
            </p>
          </div>
        </div>
      </section>

      <section style={s(`padding:40px 32px 80px;max-width:900px;margin:0 auto;text-align:center;`)}>
        <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(24px,3vw,32px);color:#0C1E20;margin:0;`)}>Questions or feedback?</h2>
        <p style={s(`font-size:16px;line-height:1.6;color:#5A6C6E;margin:14px auto 0;max-width:480px;`)}>
          We read every message. Reach the team at{' '}
          <a href="mailto:support@zeno.example.com" style={s(`color:${accent};font-weight:600;text-decoration:none;`)}>support@zeno.example.com</a>.
        </p>
        <Link to="/signup" style={s(`display:inline-flex;margin-top:28px;align-items:center;gap:8px;background:${accent};color:#fff;text-decoration:none;font-weight:700;font-size:16px;padding:14px 28px;border-radius:13px;`)}>
          Start free — 2-minute setup
        </Link>
      </section>
    </MarketingLayout>
  );
}
