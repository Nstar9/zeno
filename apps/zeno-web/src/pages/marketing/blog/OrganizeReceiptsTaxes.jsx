import { Link } from 'react-router-dom';
import { ArticleShell, H1, Lead, H2, P, Ul, accent } from '../contentHelpers';

export default function OrganizeReceiptsTaxes() {
  return (
    <ArticleShell
      eyebrow="Taxes"
      title="How to Organize Receipts for Taxes as a Freelancer | Zeno"
      description="A simple system to organize business receipts for freelance taxes: capture, categorize, store, and export — including AI receipt scanning tips."
      path="/blog/how-to-organize-receipts-for-taxes"
      datePublished="2026-07-10"
    >
      <H1>How to organize receipts for taxes as a freelancer</H1>
      <Lead>
        Tax season gets painful when receipts live in email, camera rolls, and glove compartments. Use this system year-round so quarterly estimates and annual filing don’t eat a weekend.
      </Lead>

      <H2>1. Capture everything the same day</H2>
      <P>
        Snap the paper receipt before it fades. Forward digital invoices to one place. Delay is how receipts disappear. An <Link to="/features/ai-receipt-scanning" style={{ color: accent, fontWeight: 600 }}>AI receipt scanner</Link> turns capture into structured data in seconds.
      </P>

      <H2>2. Categorize as you go</H2>
      <Ul items={[
        'Meals & entertainment',
        'Software / subscriptions',
        'Travel',
        'Office / coworking',
        'Professional services',
      ]} />
      <P>Don’t invent 40 categories. Keep a short list your accountant understands.</P>

      <H2>3. Separate personal vs business</H2>
      <P>
        Use a dedicated card when you can. When you can’t, tag the expense immediately so personal spend doesn’t pollute deductions.
      </P>

      <H2>4. Export before you file</H2>
      <P>
        Before each quarterly estimate, export Excel/CSV/PDF with supporting docs. Zeno’s <Link to="/for/small-business" style={{ color: accent, fontWeight: 600 }}>freelancer expense tracker</Link> is built for that handoff.
      </P>

      <H2>5. Fix gaps early</H2>
      <P>
        Lost a receipt? Read <Link to="/blog/lost-receipt-business-expense" style={{ color: accent, fontWeight: 600 }}>what to do when you lose a receipt</Link>. Worried about doubles? See <Link to="/blog/duplicate-expense-claims" style={{ color: accent, fontWeight: 600 }}>duplicate expense claims</Link>.
      </P>
    </ArticleShell>
  );
}
