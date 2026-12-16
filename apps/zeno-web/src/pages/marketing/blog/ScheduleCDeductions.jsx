import { Link } from 'react-router-dom';
import { ArticleShell, H1, Lead, H2, P, Ul, accent } from '../contentHelpers';

export default function ScheduleCDeductions() {
  return (
    <ArticleShell
      eyebrow="Taxes"
      title="Schedule C Deductions for Freelancers — What to Track (2026) | Zeno"
      description="Common Schedule C deductions for freelancers and self-employed workers: meals, software, travel, home office, and how to track them with receipt scanning."
      path="/blog/schedule-c-deductions-freelancers"
      datePublished="2026-07-23"
    >
      <H1>Schedule C deductions for freelancers: what to track</H1>
      <Lead>
        If you&apos;re self-employed, most business expenses flow through Schedule C. The deduction isn&apos;t the hard part — proving it is. Here&apos;s what to track and how to keep receipts organized year-round.
      </Lead>

      <H2>Common Schedule C deductions</H2>
      <Ul items={[
        'Software & subscriptions (Adobe, Figma, hosting, SaaS tools)',
        'Office supplies and equipment',
        'Travel — flights, hotels, rideshare for business trips',
        'Meals with clients (50% deductible in most cases)',
        'Professional services — accountants, lawyers, contractors',
        'Marketing & advertising',
        'Home office (simplified or actual expense method)',
        'Education directly related to your current business',
      ]} />

      <H2>What the IRS expects</H2>
      <P>
        For each expense: date, amount, vendor, business purpose, and receipt (or equivalent record). Credit card statements alone aren&apos;t enough for meals and mixed-use purchases — you need the receipt showing what was bought.
      </P>

      <H2>How to track deductions without a shoebox</H2>
      <P>
        Use an expense app that auto-maps categories to Schedule C lines. Zeno extracts receipt data with AI, applies the 50% meals rule in estimates, and exports a clean report for your accountant. See <Link to="/blog/how-to-organize-receipts-for-taxes" style={{ color: accent, fontWeight: 600 }}>how to organize receipts for taxes</Link>.
      </P>

      <H2>Disclaimer</H2>
      <P>
        This is general information, not tax advice. Rules vary by situation — confirm with a qualified tax professional.
      </P>

      <H2>Start tracking today</H2>
      <P>
        <Link to="/signup" style={{ color: accent, fontWeight: 600 }}>Try Zeno free</Link> — scanning and tracking are free. <Link to="/pricing" style={{ color: accent, fontWeight: 600 }}>Zeno Tax at $29/mo</Link> for deduction estimates, the quarterly set-aside and exports.
      </P>
    </ArticleShell>
  );
}
