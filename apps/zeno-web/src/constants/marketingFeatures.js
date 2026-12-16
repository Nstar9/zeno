/** Navigation mega-menu feature items — shared by LandingPage + MarketingLayout */

export const FEATURE_NAV_GROUPS = [
  {
    label: 'Capture & sync',
    items: [
      {
        title: 'AI receipt scanning',
        desc: 'Photo, PDF, or email — vendor, amount, date & category in seconds.',
        tier: 'Free',
        href: '/features/ai-receipt-scanning',
        landingHref: '#features',
        icon: 'scan',
      },
      {
        title: 'Email forwarding',
        desc: 'Forward invoices to one address; they become categorized expenses.',
        tier: 'Zeno Tax',
        href: '/blog/email-receipt-forwarding-guide',
        landingHref: '#features',
        icon: 'mail',
      },
      {
        title: 'Bank sync & catch',
        desc: 'Connect via Plaid and flag card charges missing receipts.',
        tier: 'Zeno Tax',
        href: '/for/small-business',
        landingHref: '#how',
        icon: 'bank',
      },
      {
        title: 'Manual entry',
        desc: 'Add expenses by hand anytime — unlimited on every plan.',
        tier: 'Free',
        href: '/signup',
        landingHref: '/signup',
        icon: 'edit',
      },
    ],
  },
  {
    label: 'Intelligence & cleanup',
    items: [
      {
        title: 'Ask Zeno AI',
        desc: '"How much for vacation?" "What should I set aside for taxes?" Answers from your real books.',
        tier: 'Zeno Tax',
        href: '/signup',
        landingHref: '#how',
        icon: 'chat',
      },
      {
        title: 'Duplicate detection',
        desc: 'Catch and merge duplicate receipts before tax season.',
        tier: 'Free',
        href: '/blog/duplicate-expense-claims',
        landingHref: '#features',
        icon: 'dup',
      },
      {
        title: 'Confidence scores',
        desc: 'Every AI read gets a score — low-confidence items flagged for review.',
        tier: 'Free',
        href: '/features/ai-receipt-scanning',
        landingHref: '#features',
        icon: 'score',
      },
      {
        title: 'Auto-categorization',
        desc: 'Expenses sorted into categories your accountant understands.',
        tier: 'Free',
        href: '/features/ai-receipt-scanning',
        landingHref: '#features',
        icon: 'tag',
      },
    ],
  },
  {
    label: 'Books & the close',
    items: [
      {
        title: 'Reviewed monthly close',
        desc: 'Zeno finds what is missing, asks you once, and a reviewer signs the month off.',
        tier: 'Zeno Books',
        href: '/pricing',
        landingHref: '#how',
        icon: 'check',
      },
      {
        title: 'One message, every question',
        desc: 'Missing receipts and unclear deposits, answered from a link — no sign-in.',
        tier: 'Zeno Books',
        href: '/pricing',
        landingHref: '#how',
        icon: 'mail',
      },
      {
        title: 'Accountant link',
        desc: 'A private, expiring link to a whole year of books. Turn it off any time.',
        tier: 'Zeno Tax',
        href: '/signup',
        landingHref: '#tax',
        icon: 'share',
      },
      {
        title: 'India: advance tax & GST',
        desc: '44ADA and 44AD, advance-tax instalments, TDS credit and GST input credit.',
        tier: 'Zeno Tax',
        href: '/signup',
        landingHref: '#tax',
        icon: 'tax',
      },
    ],
  },
  {
    label: 'Taxes, budgets & planning',
    items: [
      {
        title: 'Schedule C mapping',
        desc: 'Expenses mapped to IRS lines with live deduction estimates.',
        tier: 'Zeno Tax',
        href: '/blog/schedule-c-deductions-freelancers',
        landingHref: '#tax',
        icon: 'tax',
      },
      {
        title: 'Budgets & alerts',
        desc: 'Set category limits — nudges at 80%, 90%, and 100%.',
        tier: 'Free',
        href: '/for/small-business',
        landingHref: '#toolkit',
        icon: 'budget',
      },
      {
        title: 'Savings goals',
        desc: 'Vacation, tax reserve, emergency fund — progress from your cash flow.',
        tier: 'Free',
        href: '/signup',
        landingHref: '/signup',
        icon: 'goal',
      },
      {
        title: 'Cash runway dashboard',
        desc: 'Monthly burn, discretionary room, tax reserve, and goal progress at a glance.',
        tier: 'Free',
        href: '/for/small-business',
        landingHref: '#toolkit',
        icon: 'runway',
      },
      {
        title: 'Excel, CSV & PDF export',
        desc: 'Accountant-ready reports with Schedule C summary & receipt links.',
        tier: 'Zeno Tax',
        href: '/pricing',
        landingHref: '/pricing',
        icon: 'export',
      },
      {
        title: 'Spending analytics',
        desc: 'Vendor breakdowns, category share, and trends over time.',
        tier: 'Free',
        href: '/for/small-business',
        landingHref: '#toolkit',
        icon: 'chart',
      },
    ],
  },
];

export const FEATURE_NAV_EXTRAS = [
  { title: 'Multi-currency', desc: '20+ currencies', href: '/for/small-business', landingHref: '#toolkit' },
  { title: 'Secure storage', desc: 'Encrypted receipts', href: '/privacy', landingHref: '#toolkit' },
  { title: 'For small business', desc: 'Solo ops & teams ≤10', href: '/for/small-business', landingHref: '/for/small-business' },
  { title: 'Compare apps', desc: 'Zeno vs others', href: '/compare', landingHref: '/compare' },
];

export function featureHref(item, isLanding) {
  return isLanding ? (item.landingHref || item.href) : item.href;
}

export function isExternalNav(href) {
  return href.startsWith('http');
}
