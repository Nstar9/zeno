import { Link } from 'react-router-dom';
import { ArticleShell, H1, Lead, H2, P, Ul, CompareTable, accent } from './contentHelpers';

export default function VsShoeboxed() {
  return (
    <ArticleShell
      eyebrow="Comparison"
      title="Zeno vs Shoeboxed — AI Receipt Scanner Comparison (2026)"
      description="Zeno vs Shoeboxed for receipt scanning: compare AI extraction, pricing (free, or Zeno Tax at $29/mo, vs ~$18/mo), freelancer features, and tax exports."
      path="/compare/zeno-vs-shoeboxed"
      datePublished="2026-07-18"
    >
      <H1>Zeno vs Shoeboxed: receipt scanning compared</H1>
      <Lead>
        Shoeboxed helped popularize digital receipt storage. Zeno is a modern <Link to="/features/ai-receipt-scanning" style={{ color: accent, fontWeight: 600 }}>AI receipt scanner</Link> and expense tracker aimed at freelancers who want structured expenses — not just a shoebox in the cloud.
      </Lead>

      <H2>Quick verdict</H2>
      <P>
        Pick <strong>Zeno</strong> if you want AI categorization, budgets, analytics, and cleanup in one app — with a free tier and Zeno Tax at $29/mo. Pick <strong>Shoeboxed</strong> if your main need is archival receipt digitization with their established mail-in / scan workflows (from ~$18/mo).
      </P>

      <CompareTable
        otherLabel="Shoeboxed"
        rows={[
          { feature: 'Primary job', zeno: 'Scan → expense → insights', other: 'Digitize & store receipts' },
          { feature: 'Starting price', zeno: 'Free; Zeno Tax $29/mo', other: 'From ~$18/mo' },
          { feature: 'AI extraction', zeno: 'Vendor, amount, date, category', other: 'OCR / data extraction' },
          { feature: 'Expense analytics', zeno: 'Built-in charts & budgets', other: 'More storage-oriented' },
          { feature: 'Duplicate detection', zeno: 'Yes', other: 'Not a core pitch' },
          { feature: 'Freelancer UX', zeno: 'Designed for solo use', other: 'Broad SMB audience' },
          { feature: 'Email forward', zeno: 'Pro', other: 'Supported (varies)' },
        ]}
      />

      <H2>Why freelancers choose Zeno</H2>
      <Ul items={[
        'A free tier with AI scanning included, vs ~$18/mo for Shoeboxed Starter',
        'Receipts become categorized expenses immediately',
        'Confidence scores reduce silent OCR mistakes',
        'Budgets and alerts help control spending mid-month',
        'Exports ready for accountants (Excel, CSV, PDF)',
      ]} />

      <H2>Next steps</H2>
      <P>
        Read <Link to="/for/small-business" style={{ color: accent, fontWeight: 600 }}>Zeno for small business</Link>, compare <Link to="/compare/zeno-vs-expensify" style={{ color: accent, fontWeight: 600 }}>Zeno vs Expensify</Link>, or <Link to="/signup" style={{ color: accent, fontWeight: 600 }}>start free</Link>.
      </P>
    </ArticleShell>
  );
}
