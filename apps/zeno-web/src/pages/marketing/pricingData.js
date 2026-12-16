/** Shared pricing & comparison data for marketing pages.
 *
 *  Three tiers. The short version: scanning and
 *  tracking are free forever because they are the front door, not the
 *  product. We charge for outcomes — what your books are worth, what you
 *  owe, and what your accountant can actually use.
 */

export const PLANS = [
  {
    id: 'free',
    name: 'Free',
    tagline: 'Capture everything and see what it is worth. Free forever.',
    monthly: 0,
    annual: 0,
    cta: 'Start free — no card',
    features: [
      'Fair-use AI receipt scanning',
      'Unlimited manual entry',
      'Auto-categorization & budgets',
      'Savings goals & cash runway',
      'Duplicate detection',
      'Multi-currency support',
      'Secure receipt storage',
      'CSV export of your own data',
      'Potential-deduction preview',
    ],
  },
  {
    id: 'tax',
    name: 'Zeno Tax',
    tagline: 'See what you might deduct and what to set aside, before it is due.',
    monthly: 29,
    annual: 290,
    popular: true,
    cta: 'Get Zeno Tax',
    headline: 'Everything in Free, plus:',
    features: [
      'Full potential-deduction review (Schedule C)',
      'Estimated tax set-aside & deadline alerts',
      'Bank sync & reconciliation',
      'Email receipt forwarding',
      'Ask Zeno — your finance copilot',
      'Accountant package (Excel & PDF)',
      'Priority support',
    ],
  },
  {
    id: 'books',
    name: 'Zeno Books',
    tagline: 'Your books, closed every month by a real person. Eligible businesses.',
    monthly: 199,
    annual: 1990,
    priceFrom: true,
    cta: 'Talk to us',
    headline: 'Everything in Zeno Tax, plus:',
    features: [
      'Reviewed monthly close',
      'A human checks every category',
      'Exception queue — we chase what is missing',
      'Books prepared for accountant handoff',
      'Year-end filing package',
      'Direct line to your reviewer',
    ],
    note:
      'Simple businesses first: no payroll, inventory, complex sales tax, ' +
      'multiple entities, crypto, or large marketplace settlement volume yet.',
  },
];

/** Annual is priced at ten months. */
export const ANNUAL_MONTHS_FREE = 2;

/** Price per market, never a global price converted. Mirrors
 *  utils/plan_limits.PRICING_BY_MARKET on the server. */
export const MARKETS = {
  US: { label: 'United States', symbol: '$', prices: { tax: { monthly: 29, annual: 290 }, books: { monthly: 199, annual: 1990 } } },
  IN: { label: 'India', symbol: '₹', prices: { tax: { monthly: 499, annual: 4990 }, books: { monthly: 1499, annual: 14990 } } },
};

export const FEATURE_MATRIX = [
  { feature: 'AI receipt scans', free: 'Fair use', tax: 'Fair use', books: 'Fair use' },
  { feature: 'Manual expense entry', free: 'Unlimited', tax: 'Unlimited', books: 'Unlimited' },
  { feature: 'Auto-categorization', free: true, tax: true, books: true },
  { feature: 'Budgets & alerts', free: true, tax: true, books: true },
  { feature: 'Savings goals & cash runway', free: true, tax: true, books: true },
  { feature: 'Duplicate detection', free: true, tax: true, books: true },
  { feature: 'Multi-currency', free: true, tax: true, books: true },
  { feature: 'CSV export', free: true, tax: true, books: true },
  { feature: 'Potential-deduction review (Schedule C)', free: 'Preview', tax: 'Full', books: 'Full' },
  { feature: 'Estimated tax set-aside', free: false, tax: true, books: true },
  { feature: 'Bank sync & reconciliation', free: false, tax: true, books: true },
  { feature: 'Email receipt forwarding', free: false, tax: true, books: true },
  { feature: 'Ask Zeno', free: false, tax: true, books: true },
  { feature: 'Excel & PDF accountant package', free: false, tax: true, books: true },
  { feature: 'Reviewed monthly close (human)', free: false, tax: false, books: 'Eligible businesses' },
  { feature: 'Year-end filing package', free: false, tax: false, books: true },
];

export const COMPETITOR_PRICING = [
  {
    name: 'Zeno Tax',
    free: 'Fair-use scanning',
    paid: '$29/mo',
    highlight: true,
    bestFor: 'Freelancers & small businesses filing a Schedule C',
  },
  {
    name: 'Keeper',
    free: 'No free tier',
    paid: 'From ~$20/mo',
    bestFor: 'Deduction finding only',
  },
  {
    name: 'QuickBooks Solopreneur',
    free: '30-day trial',
    paid: 'From ~$20/mo',
    bestFor: 'Full accounting + mileage',
  },
  {
    name: 'A CPA at year end',
    free: '—',
    paid: '$500–1,500 / year',
    bestFor: 'Filing, once, with whatever you hand them',
  },
  {
    name: 'Outsourced bookkeeping',
    free: '—',
    paid: '~$300/mo',
    bestFor: 'Businesses who want it fully off their plate',
  },
];

export const PRICING_FAQ = [
  {
    q: 'Is scanning really free?',
    a: 'Yes, on fair use. Scan every receipt your business has, forever, at no cost. We used to cap it at 5 a month and that was a mistake — a half-empty account cannot tell you what you might deduct. The only ceiling now is an anti-abuse limit set far above real use; if you somehow reach it we raise it, we do not sell you a plan.',
  },
  {
    q: 'What do I actually pay for, then?',
    a: 'Outcomes. Zeno Tax reviews your records for potential deductions, estimates what to set aside for tax, and hands your accountant a package they can work from. Free keeps your evidence tidy; paid turns it into clean books and tax clarity.',
  },
  {
    q: 'What is the difference between Zeno Tax and Zeno Books?',
    a: 'Zeno Tax is software — you review your own books with a lot of help. Zeno Books is a service: every month a reviewer checks your categories, chases what is missing, and closes the month so your books are prepared for accountant handoff. Books starts with simple businesses — no payroll, inventory, complex sales tax, multiple entities, crypto, or heavy marketplace settlement yet — because we will not take on work we cannot do to standard.',
  },
  {
    q: 'How much can Zeno actually save me?',
    a: 'It depends entirely on your business, and we will not pretend otherwise. What Zeno does is make sure nothing potentially deductible goes unnoticed because it was sitting in a shoebox. Your dashboard shows potential deductions and an estimated set-aside at a disclosed rate — an estimate for planning, not tax advice. Confirm with a qualified tax professional before filing.',
  },
  {
    q: 'I am already on the $8 Pro plan. What happens to me?',
    a: 'Nothing changes and nothing gets taken away. You keep every Zeno Tax feature at $8/mo for as long as you stay subscribed. You believed in this early; we are not going to re-price you for it.',
  },
  {
    q: 'Is there an annual plan?',
    a: 'Yes — Zeno Tax is $290/year, which is two months free. Tax is an annual problem, so most people take the annual plan.',
  },
  {
    q: 'Can I cancel anytime?',
    a: 'Yes. Cancel from Settings → Manage billing. You keep access until the end of your billing period, and your data stays exportable either way.',
  },
  {
    q: 'Do you offer refunds?',
    a: 'Yes — 7-day money-back guarantee on your first payment. See our refund policy for details.',
  },
  {
    q: 'Is Zeno tax advice?',
    a: 'No. Zeno gives you estimates, organised books, and a Schedule C mapping so you or your accountant can file accurately. It is not a substitute for a licensed tax professional, and we say so everywhere the numbers appear.',
  },
];

export const COMPARISONS = [
  {
    slug: 'zeno-vs-expensify',
    title: 'Zeno vs Expensify',
    description: 'Tax outcomes for small businesses vs corporate expense reports.',
    competitor: 'Expensify',
  },
  {
    slug: 'zeno-vs-shoeboxed',
    title: 'Zeno vs Shoeboxed',
    description: 'Deduction finding and tax-ready books vs receipt digitization.',
    competitor: 'Shoeboxed',
  },
  {
    slug: 'zeno-vs-quickbooks',
    title: 'Zeno vs QuickBooks',
    description: 'Tax-first books for a Schedule C vs a full accounting suite.',
    competitor: 'QuickBooks',
  },
  {
    slug: 'zeno-vs-freshbooks',
    title: 'Zeno vs FreshBooks',
    description: 'Deductions and quarterly estimates vs invoicing-first bookkeeping.',
    competitor: 'FreshBooks',
  },
];

export const PRICING_JSON_LD = {
  '@context': 'https://schema.org',
  '@type': 'Product',
  name: 'Zeno',
  description:
    'AI-native bookkeeping and tax for independent businesses — free receipt capture, a Schedule C potential-deduction review, estimated tax set-aside, and an accountant-ready package.',
  brand: { '@type': 'Brand', name: 'Zeno' },
  offers: [
    {
      '@type': 'Offer',
      name: 'Free',
      price: '0',
      priceCurrency: 'USD',
      description: 'Fair-use AI receipt scanning, categorization, budgets and CSV export',
      availability: 'https://schema.org/InStock',
      url: 'https://zeno.example.com/signup',
    },
    {
      '@type': 'Offer',
      name: 'Zeno Tax',
      price: '29',
      priceCurrency: 'USD',
      priceValidUntil: '2027-12-31',
      description:
        'Schedule C potential-deduction review, estimated tax set-aside, bank sync, Ask Zeno and the accountant package',
      availability: 'https://schema.org/InStock',
      url: 'https://zeno.example.com/pricing',
      billingDuration: 'P1M',
    },
    {
      '@type': 'Offer',
      name: 'Zeno Books',
      price: '199',
      priceCurrency: 'USD',
      priceValidUntil: '2027-12-31',
      description: 'Everything in Zeno Tax plus a human-reviewed monthly close for eligible businesses',
      availability: 'https://schema.org/InStock',
      url: 'https://zeno.example.com/pricing',
      billingDuration: 'P1M',
    },
  ],
};
