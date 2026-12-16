/** Shared FAQ content — landing, Help, and FAQPage JSON-LD */

export const LANDING_FAQ = [
  {
    q: 'What is Zeno?',
    a: 'An AI finance team for independent businesses. Zeno reads your receipts, matches your bank charges, works out what you can deduct and what to set aside for tax, and — on Zeno Books — closes your month with a real person signing off. It does the work and escalates only what needs your judgment.',
  },
  {
    q: 'Who is Zeno for?',
    a: 'Freelancers, consultants, sole proprietors and small businesses that want their books done rather than another dashboard. Zeno Books today serves sole proprietors and single-member LLCs in the United States, and proprietorships in India, with no payroll or inventory. Zeno Tax serves anyone in either country.',
  },
  {
    q: 'What happens in a monthly close?',
    a: 'Zeno checks every transaction in the month: receipts still being read, charges with no receipt, deposits that may not be income, categories that do not fit. It sends you one message with every question in it, suggests the likely answers, and a reviewer signs the month off. After that, the reviewed numbers cannot silently change.',
  },
  {
    q: 'Does Zeno work in India?',
    a: 'Yes. The tax year runs April to March, the estimate follows the presumptive schemes (44ADA for professionals, 44AD for other businesses) or proper books above the limits, advance-tax instalments are tracked, TDS your clients deducted comes off the estimate, and GST input credit is counted from invoices with a GSTIN. Statements from HDFC, ICICI, SBI, Axis and Kotak import directly. Pricing is in rupees.',
  },
  {
    q: 'Is this tax advice?',
    a: 'No. Every number is an estimate, with the rate and the working disclosed, for planning. Confirm with a CPA or Chartered Accountant before paying or filing. Zeno never files or pays anything on your behalf.',
  },
  {
    q: 'Is my financial data secure?',
    a: 'Receipts are stored privately on Google Cloud, encrypted in transit and at rest, and never sold or used to train anyone else\'s models. Bank connections are read-only. Every change to your books is recorded in an append-only ledger the database itself will not let anyone rewrite.',
  },
  {
    q: 'How accurate is the receipt reading?',
    a: 'Every receipt is read by a fast model and, when the reading is uncertain or incomplete, read again by a stronger one. Nothing is guessed: a date or category Zeno cannot read is left blank and flagged rather than invented. Accuracy is measured continuously against the corrections customers make.',
  },
  {
    q: 'Can my accountant see my books?',
    a: 'Yes. Make a private link to a whole year — income, totals by tax line, every receipt, and what is still open. It expires, you can turn it off at any time, and you can see how often it was opened.',
  },
  {
    q: 'Can I connect my bank?',
    a: 'In the US, through Plaid, read-only. Everywhere, by uploading a statement — Zeno reads the file, works out which way round the dates are, and turns UPI and card narrations into real payee names.',
  },
  {
    q: 'Do I need a credit card to start?',
    a: 'No. Scanning and tracking are free, with no card. You pay for outcomes: Zeno Tax when you want the numbers, Zeno Books when you want the month closed for you.',
  },
  {
    q: 'Is there a mobile app?',
    a: 'Zeno works in any mobile browser today, and the monthly questions are answered from a link that works on a phone. Native iOS and Android apps are being built on the same account.',
  },
];

export const HELP_FAQ = [
  {
    q: 'How does Zeno read my receipts?',
    a: 'Snap a photo, upload a PDF, or forward an email (Pro). Zeno extracts vendor, amount, date, and category automatically and shows a confidence score so you know when to double-check.',
  },
  {
    q: 'What can I ask Ask Zeno?',
    a: 'Open Ask Zeno from the sidebar. Try "What\'s my top spending category this month?", "How much should I set aside for taxes?", or "Show my savings goal progress." It reads your live books — Pro required.',
  },
  {
    q: 'How do savings goals and cash runway work?',
    a: 'Goals → create a target (tax reserve, equipment, etc.) and track progress from your cash flow. Dashboard and Analytics show cash runway: monthly burn, discretionary room, and goal progress at a glance.',
  },
  {
    q: 'Is my bank connection safe?',
    a: 'Zeno connects through Plaid read-only — it can see transactions but never move money. Disconnect anytime from Banks in the app.',
  },
  {
    q: 'How are deduction estimates calculated?',
    a: 'Zeno maps categories to common Schedule C lines and totals what qualifies. Estimates are planning aids, not tax advice — export the report for your accountant.',
  },
  {
    q: 'What are the free vs Pro limits?',
    a: 'Free: unlimited AI scans and manual entry, budgets, savings goals, cash runway, duplicate detection, CSV export. Zeno Tax ($29/mo): Schedule C deduction finder, quarterly tax estimates, bank sync, email forwarding, Ask Zeno, Excel and PDF accountant package. Zeno Books ($199/mo) adds a reviewed monthly close by a real person.',
  },
  {
    q: 'How do I forward receipt emails?',
    a: 'Pro users: find your address on Dashboard or Settings → Email receipt forwarding (receipts.zeno.example.com). Forward invoices and ride-share receipts — they appear in Expenses after processing.',
  },
  {
    q: 'How do exports work?',
    a: 'Analytics or Expenses → Export. Choose Excel, CSV, or PDF with date range and categories. PDF and full exports include Schedule C summary and receipt links — Pro for unlimited exports.',
  },
  {
    q: 'Can I get a refund on Pro?',
    a: 'Yes — 7-day money-back on your first Pro payment. See our Refund Policy or email support@zeno.example.com.',
  },
];

/** Build schema.org FAQPage JSON-LD from FAQ array */
export function faqPageJsonLd(faqs) {
  return {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: faqs.map(({ q, a }) => ({
      '@type': 'Question',
      name: q,
      acceptedAnswer: { '@type': 'Answer', text: a },
    })),
  };
}
