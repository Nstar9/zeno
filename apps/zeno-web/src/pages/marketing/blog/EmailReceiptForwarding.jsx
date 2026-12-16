import { Link } from 'react-router-dom';
import { ArticleShell, H1, Lead, H2, P, Ul, accent } from '../contentHelpers';

export default function EmailReceiptForwarding() {
  return (
    <ArticleShell
      eyebrow="Pro tip"
      title="Email Receipt Forwarding — Automate Expense Capture | Zeno"
      description="How email receipt forwarding works: forward invoices and order confirmations to one address and turn them into categorized expenses automatically."
      path="/blog/email-receipt-forwarding-guide"
      datePublished="2026-07-21"
    >
      <H1>Email receipt forwarding: automate expense capture</H1>
      <Lead>
        Half your business receipts arrive by email — SaaS invoices, Amazon orders, flight confirmations. Forwarding them to one address beats screenshotting every PDF.
      </Lead>

      <H2>How it works</H2>
      <P>
        Zeno Pro gives you a personal receipt inbox (e.g. receipts+you@zeno.example.com). Forward any email with a receipt or invoice attachment; AI extracts vendor, amount, date, and category into your expense list.
      </P>

      <H2>What to forward</H2>
      <Ul items={[
        'SaaS subscription renewals (Notion, GitHub, Zoom, etc.)',
        'Online shopping order confirmations with totals',
        'Flight, hotel, and rideshare receipts',
        'Contractor invoices paid via email',
        'Coworking and domain renewal receipts',
      ]} />

      <H2>Pro tips</H2>
      <Ul items={[
        'Set up auto-forward rules in Gmail/Outlook for senders like AWS, Stripe, Uber',
        'Forward the original email — don\'t strip attachments',
        'One receipt per forward works best for AI accuracy',
        'Review flagged low-confidence reads the same week',
      ]} />

      <H2>Email forward vs photo scan</H2>
      <P>
        Use both: photo scan for in-person purchases, email forward for digital. Together they cover 95% of freelancer receipts without manual data entry. Compare <Link to="/blog/how-to-scan-receipts-with-your-phone" style={{ color: accent, fontWeight: 600 }}>phone scanning tips</Link> and see <Link to="/pricing" style={{ color: accent, fontWeight: 600 }}>Pro pricing</Link>.
      </P>
    </ArticleShell>
  );
}
