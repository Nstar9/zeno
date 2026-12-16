import { Link } from 'react-router-dom';
import SeoHead from '../../components/SeoHead';
import MarketingLayout, { s, accent } from '../../components/MarketingLayout';

export default function AiReceiptScanning() {
  const jsonLd = {
    '@context': 'https://schema.org',
    '@type': 'WebPage',
    name: 'AI Receipt Scanner',
    description: 'Scan receipts with AI — photo, PDF, or email forward. Zeno extracts vendor, amount, date, and category in seconds.',
    url: 'https://zeno.example.com/features/ai-receipt-scanning',
  };

  return (
    <MarketingLayout>
      <SeoHead
        title="AI Receipt Scanner App — Scan Photos, PDFs & Email | Zeno"
        description="AI receipt scanner for freelancers and small business. Snap a photo, upload a PDF, or forward an email — Zeno extracts vendor, amount, date, and category automatically."
        path="/features/ai-receipt-scanning"
        jsonLd={jsonLd}
      />

      <section style={s(`padding:48px 32px 40px;max-width:1100px;margin:0 auto;`)}>
        <div style={s(`max-width:720px;`)}>
          <div style={s(`display:inline-flex;align-items:center;gap:8px;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);color:#0A6B62;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>
            AI Receipt Scanning
          </div>
          <h1 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(36px,5vw,58px);line-height:1.05;letter-spacing:-.025em;color:#0C1E20;margin:20px 0 0;`)}>
            The AI receipt scanner that actually finishes the job.
          </h1>
          <p style={s(`font-size:18px;line-height:1.6;color:#46595B;margin:20px 0 0;`)}>
            Drop in a photo, a PDF, or forward the receipt email. Zeno reads it and returns clean, structured expense data — vendor, amount, date, and category — in seconds. No typing. No spreadsheet cleanup later.
          </p>
          <div style={s(`display:flex;flex-wrap:wrap;gap:14px;margin-top:28px;`)}>
            <Link to="/signup" style={s(`display:inline-flex;background:${accent};color:#fff;text-decoration:none;font-weight:700;font-size:16px;padding:14px 26px;border-radius:13px;`)}>Try receipt scanning free</Link>
            <Link to="/for/small-business" style={s(`display:inline-flex;background:#fff;color:#0C1E20;text-decoration:none;font-weight:600;font-size:16px;padding:14px 24px;border-radius:13px;border:1px solid rgba(12,30,32,.12);`)}>For small business</Link>
          </div>
        </div>
      </section>

      <section style={s(`padding:40px 32px;max-width:1100px;margin:0 auto;`)}>
        <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(28px,3.5vw,40px);color:#0C1E20;margin:0;`)}>How AI receipt scanning works</h2>
        <div className="mkt-grid-3" style={s(`display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin-top:28px;`)}>
          {[
            { t: '1. Capture', d: 'Snap a photo, upload a PDF, or forward the receipt to your Zeno email address.' },
            { t: '2. Extract', d: 'AI pulls vendor, amount, date, tax, and category — with a confidence score on every read.' },
            { t: '3. Save', d: 'Expense lands in your ledger, categorized and searchable. Low-confidence reads get flagged for review.' },
          ].map((x) => (
            <div key={x.t} style={s(`background:#fff;border:1px solid rgba(12,30,32,.08);border-radius:18px;padding:26px;`)}>
              <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:20px;color:#0C1E20;margin:0;`)}>{x.t}</h3>
              <p style={s(`font-size:15px;line-height:1.55;color:#5A6C6E;margin:12px 0 0;`)}>{x.d}</p>
            </div>
          ))}
        </div>
      </section>

      <section style={s(`padding:40px 32px 80px;max-width:1100px;margin:0 auto;`)}>
        <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(28px,3.5vw,40px);color:#0C1E20;margin:0;`)}>Why small businesses switch to Zeno</h2>
        <ul style={s(`margin:24px 0 0;padding:0;list-style:none;display:flex;flex-direction:column;gap:14px;max-width:700px;`)}>
          {[
            '90%+ extraction accuracy on most receipts',
            'Automatic categorization as receipts land',
            'Duplicate detection so you don’t claim twice',
            'Savings goals and cash runway from your real spending',
            'One-click Excel, CSV, and PDF exports for your accountant',
            'Multi-currency support for travel and international clients',
          ].map((item) => (
            <li key={item} style={s(`display:flex;gap:12px;font-size:17px;color:#2C3E40;font-weight:500;`)}>
              <span style={s(`color:${accent};font-weight:700;`)}>✓</span>
              {item}
            </li>
          ))}
        </ul>
        <p style={s(`margin-top:36px;font-size:16px;color:#5A6C6E;max-width:640px;line-height:1.55;`)}>
          Looking for more than scanning? Zeno also helps <Link to="/for/small-business" style={s(`color:${accent};font-weight:600;`)}>small businesses track expenses</Link> with budgets, savings goals, cash runway, and tax-ready reports. See <Link to="/pricing" style={s(`color:${accent};font-weight:600;`)}>pricing</Link>.
        </p>
      </section>
    </MarketingLayout>
  );
}
