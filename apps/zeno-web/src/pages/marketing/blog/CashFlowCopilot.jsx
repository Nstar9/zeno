import { Link } from 'react-router-dom';
import { ArticleShell, H1, Lead, H2, P, Ul, accent } from '../contentHelpers';

export default function CashFlowCopilot() {
  return (
    <ArticleShell
      eyebrow="Guide"
      title="What Is a Cash-Flow Copilot? (2026 Guide) | Zeno"
      description="What Zeno's AI copilot does for small and medium businesses: receipt capture, bank sync, budgets, savings goals, and plain-English answers from your real books."
      path="/blog/cash-flow-copilot-guide"
      datePublished="2026-07-26"
    >
      <H1>What is a cash-flow copilot?</H1>
      <Lead>
        A cash-flow copilot sits on top of your expense books and answers the questions spreadsheets can&apos;t: How much can I spend? What should I set aside for taxes? Am I on track for my goals? It combines receipt capture, categorization, and AI — so planning runs from real numbers, not guesses.
      </Lead>

      <H2>Cash-flow copilot vs expense tracker vs accounting software</H2>
      <Ul items={[
        'Expense tracker: captures and categorizes receipts — stops at the ledger',
        'Accounting software (QuickBooks, Xero): full books, invoicing, payroll — heavy for solo ops',
        'Cash-flow copilot: expense capture plus planning — budgets, goals, runway, and natural-language answers',
      ]} />

      <H2>What to look for in a cash-flow copilot</H2>
      <Ul items={[
        'AI receipt scanning with confidence scores and duplicate detection',
        'Bank sync that flags charges missing receipts',
        'Budgets and savings goals tied to actual spending',
        'Cash runway dashboard — monthly burn and discretionary room',
        'Ask-in-plain-English from your books ("How much for vacation?")',
        'Tax-ready exports with Schedule C mapping',
      ]} />

      <H2>How Zeno works as a cash-flow copilot</H2>
      <P>
        Zeno reads receipts (photo, PDF, or email forward on Zeno Tax), connects to your bank via Plaid, and surfaces deductions, missing receipts, savings goal progress, and cash runway on your dashboard. Ask Zeno answers planning questions from your live data — part of Zeno Tax at $29/mo. Start free: scanning is included. See{' '}
        <Link to="/pricing" style={{ color: accent, fontWeight: 600 }}>pricing</Link>
        {' '}and the{' '}
        <Link to="/for/small-business" style={{ color: accent, fontWeight: 600 }}>small business guide</Link>.
      </P>

      <H2>Related guides</H2>
      <P>
        <Link to="/blog/small-business-expense-tracker" style={{ color: accent, fontWeight: 600 }}>Small business expense tracker</Link>
        {' · '}
        <Link to="/blog/best-expense-tracker-for-freelancers" style={{ color: accent, fontWeight: 600 }}>Best expense tracker for freelancers</Link>
        {' · '}
        <Link to="/compare" style={{ color: accent, fontWeight: 600 }}>Compare apps</Link>
      </P>
    </ArticleShell>
  );
}
