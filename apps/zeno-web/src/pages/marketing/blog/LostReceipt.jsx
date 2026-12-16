import { Link } from 'react-router-dom';
import { ArticleShell, H1, Lead, H2, P, Ul, accent } from '../contentHelpers';

export default function LostReceipt() {
  return (
    <ArticleShell
      eyebrow="Guide"
      title="Lost a Receipt for a Business Expense? What to Do | Zeno"
      description="Lost a business receipt? Here’s how to document the expense, what the IRS generally expects, and how to prevent missing receipts next time."
      path="/blog/lost-receipt-business-expense"
      datePublished="2026-07-10"
    >
      <H1>Lost a receipt for a business expense? What to do</H1>
      <Lead>
        It happens: the Uber email vanished, the paper faded, the client dinner receipt stayed at the restaurant. You can often still document the expense — and you can build a system so it happens less.
      </Lead>

      <H2>Immediate steps</H2>
      <Ul items={[
        'Check email, SMS, bank/card statements, and merchant apps for a digital copy',
        'Request a duplicate from the vendor when possible',
        'Write a contemporaneous note: date, amount, vendor, business purpose, who attended',
        'Attach the bank line item as supporting evidence in your expense tool',
      ]} />

      <H2>Prevention beats reconstruction</H2>
      <P>
        Forward receipts the day they arrive. Snap paper receipts before they leave your pocket. Tools like Zeno’s <Link to="/features/ai-receipt-scanning" style={{ color: accent, fontWeight: 600 }}>AI receipt scanning</Link> make capture nearly frictionless. The upcoming Catch feature is designed to flag charges without receipts — so gaps surface before tax season.
      </P>

      <H2>Related reading</H2>
      <P>
        <Link to="/blog/how-to-organize-receipts-for-taxes" style={{ color: accent, fontWeight: 600 }}>Organize receipts for taxes</Link>
        {' · '}
        <Link to="/blog/best-receipt-scanner-for-freelancers" style={{ color: accent, fontWeight: 600 }}>Best receipt scanner for freelancers</Link>
        {' · '}
        <Link to="/signup" style={{ color: accent, fontWeight: 600 }}>Start Zeno free</Link>
      </P>
      <P style={{ fontSize: 13, color: '#748587', marginTop: 24 }}>
        This is general information, not tax advice. Rules vary; confirm with your accountant or tax professional.
      </P>
    </ArticleShell>
  );
}
