import { Link } from 'react-router-dom';
import { ArticleShell, H1, Lead, H2, P, Ul, accent } from '../contentHelpers';

export default function DuplicateClaims() {
  return (
    <ArticleShell
      eyebrow="Cleanup"
      title="How to Catch Duplicate Expense Claims Before Tax Season | Zeno"
      description="Duplicate receipts inflate deductions and create audit risk. Learn why duplicates happen and how automatic detection keeps freelance books clean."
      path="/blog/duplicate-expense-claims"
      datePublished="2026-07-10"
    >
      <H1>How to catch duplicate expense claims before tax season</H1>
      <Lead>
        The same Uber ride uploaded twice. A forwarded email and a photo of the same bill. Duplicates are easy to create and expensive to explain. Clean books need automatic detection — not a heroic spreadsheet pass in April.
      </Lead>

      <H2>Why duplicates happen</H2>
      <Ul items={[
        'Photo + email forward of the same receipt',
        'Re-uploading after a failed sync',
        'Shared cards / assistants submitting the same expense',
        'Similar amounts on the same day from the same vendor',
      ]} />

      <H2>What good software does</H2>
      <P>
        Zeno’s cleanup flow flags likely duplicates so you merge or discard before they hit exports. Pair that with <Link to="/features/ai-receipt-scanning" style={{ color: accent, fontWeight: 600 }}>AI scanning</Link> confidence scores and you review the messy 5% instead of every line.
      </P>

      <H2>Manual checklist (if you’re still in sheets)</H2>
      <Ul items={[
        'Sort by date + amount + vendor',
        'Search for near-identical timestamps',
        'Reconcile against bank exports once a month',
      ]} />

      <H2>Next</H2>
      <P>
        See <Link to="/for/small-business" style={{ color: accent, fontWeight: 600 }}>Zeno for small business</Link> or <Link to="/signup" style={{ color: accent, fontWeight: 600 }}>start free</Link>. More guides on the <Link to="/blog" style={{ color: accent, fontWeight: 600 }}>blog</Link>.
      </P>
    </ArticleShell>
  );
}
