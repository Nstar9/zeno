import { Link } from 'react-router-dom';
import { ArticleShell, H1, Lead, H2, P, Ul, accent } from '../contentHelpers';

export default function SelfEmployedTaxDeductions() {
  return (
    <ArticleShell
      eyebrow="Taxes"
      title="Self-Employed Tax Deductions Checklist (2026) | Zeno"
      description="Checklist of tax deductions for self-employed workers and freelancers: what counts, what receipts you need, and how to track deductions all year."
      path="/blog/self-employed-tax-deductions-checklist"
      datePublished="2026-07-17"
    >
      <H1>Self-employed tax deductions checklist</H1>
      <Lead>
        Missing deductions costs real money. Missing receipts costs you if the IRS asks. Use this checklist to track what you can deduct — and keep proof organized from day one.
      </Lead>

      <H2>Business expense checklist</H2>
      <Ul items={[
        '☐ Software & cloud services (hosting, domains, dev tools)',
        '☐ Phone & internet (business-use percentage)',
        '☐ Home office (dedicated space only)',
        '☐ Travel — transport, lodging, parking for business trips',
        '☐ Meals — client meetings (50% rule applies)',
        '☐ Professional development related to current work',
        '☐ Insurance — liability, professional, health (rules vary)',
        '☐ Bank & payment processing fees',
        '☐ Marketing — ads, website, business cards',
        '☐ Contract labor & subcontractors (1099s)',
      ]} />

      <H2>Receipts you must keep</H2>
      <P>
        Any expense over $75 generally needs a receipt. Under $75, a detailed log may suffice for some categories — but receipts are always safer. For meals, travel, and mixed-use items, always keep the original.
      </P>

      <H2>Track as you go — not in April</H2>
      <P>
        The freelancers who save the most on taxes aren&apos;t the ones with the best accountant in April — they&apos;re the ones who captured every receipt in real time. An <Link to="/features/ai-receipt-scanning" style={{ color: accent, fontWeight: 600 }}>AI receipt scanner</Link> like Zeno turns that into a two-minute daily habit instead of a quarterly panic.
      </P>

      <H2>More tax guides</H2>
      <P>
        <Link to="/blog/schedule-c-deductions-freelancers" style={{ color: accent, fontWeight: 600 }}>Schedule C deductions</Link>
        {' · '}
        <Link to="/blog/how-to-organize-receipts-for-taxes" style={{ color: accent, fontWeight: 600 }}>Organize receipts for taxes</Link>
        {' · '}
        <Link to="/blog/lost-receipt-business-expense" style={{ color: accent, fontWeight: 600 }}>Lost receipt guide</Link>
      </P>
    </ArticleShell>
  );
}
