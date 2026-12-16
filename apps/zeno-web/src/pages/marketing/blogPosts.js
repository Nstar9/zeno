import { scheduledPostsMeta, isPostPublished } from './blog/scheduledArticles';

const LEGACY_BLOG_POSTS = [
  {
    slug: 'cash-flow-copilot-guide',
    title: 'What Is a Cash-Flow Copilot? (2026 Guide)',
    description: 'What Zeno\'s AI copilot does for small and medium businesses: receipt capture, budgets, savings goals, runway, and plain-English answers from your real books.',
    date: '2026-07-26',
    eyebrow: 'Guide',
  },
  {
    slug: 'ai-expense-app-alternatives-2026',
    title: 'Best AI Expense App Alternatives (2026)',
    description: 'Zeno vs Expensify, Ramp, QuickBooks, FreshBooks, and Shoeboxed — who each fits and honest pricing.',
    date: '2026-07-26',
    eyebrow: 'Alternatives',
  },
  {
    slug: 'small-business-expense-tracker',
    title: 'Best Small Business Expense Tracker (2026)',
    description: 'How to choose a small business expense tracker: AI scanning, budgets, savings goals, cash runway, and tax-ready exports.',
    date: '2026-07-26',
    eyebrow: 'Guide',
  },
  {
    slug: 'how-to-scan-receipts-with-your-phone',
    title: 'How to Scan Receipts With Your Phone (2026)',
    description: 'Step-by-step guide to scanning receipts with your phone: camera tips, PDF uploads, email forwarding, and AI extraction.',
    date: '2026-07-26',
    eyebrow: 'How-to',
  },
  {
    slug: 'best-expense-tracker-for-freelancers',
    title: 'Best Expense Tracker for Freelancers (2026)',
    description: 'What makes the best expense tracker for freelancers: AI receipt scanning, auto-categorization, tax exports, and budgets.',
    date: '2026-07-25',
    eyebrow: 'Guide',
  },
  {
    slug: 'expense-app-pricing-comparison-2026',
    title: 'Expense App Pricing Compared (2026)',
    description: 'Honest pricing comparison: Zeno (free, or Zeno Tax at $29/mo) vs Expensify, Shoeboxed, QuickBooks, and FreshBooks.',
    date: '2026-07-24',
    eyebrow: 'Pricing',
  },
  {
    slug: 'schedule-c-deductions-freelancers',
    title: 'Schedule C Deductions for Freelancers',
    description: 'Common Schedule C deductions for freelancers: meals, software, travel, home office, and how to track them.',
    date: '2026-07-23',
    eyebrow: 'Taxes',
  },
  {
    slug: 'email-receipt-forwarding-guide',
    title: 'Email Receipt Forwarding Guide',
    description: 'How email receipt forwarding works: automate expense capture by forwarding invoices to one address.',
    date: '2026-07-21',
    eyebrow: 'Pro tip',
  },
  {
    slug: 'expensify-alternatives-for-freelancers',
    title: 'Best Expensify Alternatives for Freelancers',
    description: 'Top Expensify alternatives for solo operators: simpler pricing, AI receipt scanning, no per-seat fees.',
    date: '2026-07-19',
    eyebrow: 'Alternatives',
  },
  {
    slug: 'duplicate-expense-claims',
    title: 'How to Catch Duplicate Expense Claims Before Tax Season',
    description: 'Why duplicate receipts happen, the audit risk, and how automatic duplicate detection keeps your books clean.',
    date: '2026-07-16',
    eyebrow: 'Cleanup',
  },
  {
    slug: 'self-employed-tax-deductions-checklist',
    title: 'Self-Employed Tax Deductions Checklist (2026)',
    description: 'Checklist of tax deductions for self-employed workers: what counts, what receipts you need, and how to track all year.',
    date: '2026-07-17',
    eyebrow: 'Taxes',
  },
  {
    slug: 'lost-receipt-business-expense',
    title: 'Lost a Receipt for a Business Expense? What to Do',
    description: 'Steps to take when you lose a receipt, how to document the expense, and how tools like Zeno help catch missing receipts earlier.',
    date: '2026-07-14',
    eyebrow: 'Guide',
  },
  {
    slug: 'how-to-organize-receipts-for-taxes',
    title: 'How to Organize Receipts for Taxes as a Freelancer',
    description: 'A practical system to organize business receipts for quarterly and annual taxes — including AI scanning and export tips.',
    date: '2026-07-12',
    eyebrow: 'Taxes',
  },
  {
    slug: 'best-receipt-scanner-for-freelancers',
    title: 'Best Receipt Scanner App for Freelancers (2026)',
    description: 'What to look for in a receipt scanner if you freelance: AI accuracy, email forward, tax exports, and cleanup.',
    date: '2026-07-10',
    eyebrow: 'Guide',
  },
];

/** All posts merged and sorted newest-first; index/feed filter with publishedBlogPosts(). */
export const BLOG_POSTS = [...scheduledPostsMeta(), ...LEGACY_BLOG_POSTS].sort(
  (a, b) => b.date.localeCompare(a.date),
);

export function publishedBlogPosts() {
  return BLOG_POSTS.filter((p) => isPostPublished(p.date));
}
