import { Link } from 'react-router-dom';
import { ArticleShell, H1, Lead, H2, P, Ul, accent } from '../contentHelpers';

export default function ScanReceiptsPhone() {
  return (
    <ArticleShell
      eyebrow="How-to"
      title="How to Scan Receipts With Your Phone (2026 Guide) | Zeno"
      description="Step-by-step guide to scanning receipts with your phone: camera tips, PDF uploads, email forwarding, and AI extraction for accurate expense tracking."
      path="/blog/how-to-scan-receipts-with-your-phone"
      datePublished="2026-07-26"
    >
      <H1>How to scan receipts with your phone</H1>
      <Lead>
        Your phone is the best receipt scanner you already own. The trick isn&apos;t the camera — it&apos;s building a habit and using AI so the receipt becomes a categorized expense, not another photo lost in your camera roll.
      </Lead>

      <H2>Step 1: Capture immediately</H2>
      <P>
        Scan before you leave the store or close the email. Thermal receipts fade in weeks; inbox receipts get buried. Open your expense app, snap the receipt, and move on.
      </P>

      <H2>Step 2: Get a flat, well-lit photo</H2>
      <Ul items={[
        'Lay the receipt on a dark surface — contrast helps OCR',
        'Avoid shadows and glare from overhead lights',
        'Include the full receipt: vendor, date, total, and line items',
        'For long receipts, capture top and bottom in two photos if needed',
      ]} />

      <H2>Step 3: Let AI extract the data</H2>
      <P>
        Modern apps like Zeno use AI — not just OCR — to read vendor, amount, date, and category. Check the confidence score; fix anything flagged low before you forget what you bought.
      </P>

      <H2>Step 4: Forward digital receipts by email</H2>
      <P>
        For online purchases, forward the invoice to your dedicated receipt address (Zeno Pro). No screenshot needed — the PDF becomes an expense automatically. Read our <Link to="/blog/email-receipt-forwarding-guide" style={{ color: accent, fontWeight: 600 }}>email forwarding guide</Link>.
      </P>

      <H2>Step 5: Review weekly, not at tax time</H2>
      <P>
        Spend five minutes every Friday confirming categories and catching duplicates. Your future self filing quarterly taxes will thank you. Start with Zeno&apos;s <Link to="/features/ai-receipt-scanning" style={{ color: accent, fontWeight: 600 }}>AI receipt scanning</Link> — free, no credit card.
      </P>
    </ArticleShell>
  );
}
