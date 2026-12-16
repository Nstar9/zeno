import SeoHead from '../../components/SeoHead';
import MarketingLayout, { s } from '../../components/MarketingLayout';

// Shared styles so the long document stays readable.
const H2 = s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`);
const LINK = { color: '#0E8C80', fontWeight: 600 };

export default function Privacy() {
  return (
    <MarketingLayout>
      <SeoHead
        title="Privacy Policy | Zeno"
        description="How Zeno collects, uses, and protects your data. Receipts are stored privately and encrypted. We never sell your data and we don't store full card numbers."
        path="/privacy"
      />

      <article style={s(`padding:48px 32px 100px;max-width:760px;margin:0 auto;`)}>
        <h1 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(32px,4vw,48px);color:#0C1E20;margin:0;`)}>Privacy Policy</h1>
        <p style={s(`font-size:14px;color:#748587;margin:12px 0 0;`)}>Last updated: July 10, 2026</p>

        <div style={s(`font-size:16px;line-height:1.7;color:#46595B;margin-top:32px;display:flex;flex-direction:column;gap:20px;`)}>
          <p>
            Zeno (“we”, “us”) operates zeno.example.com. Zeno is run by the operator of this site. This policy explains what we collect, why, how we protect it, and the choices and rights you have. Questions or requests: email <a href="mailto:support@zeno.example.com" style={LINK}>support@zeno.example.com</a>.
          </p>
          <p>
            This policy is written to work for users in India (Digital Personal Data Protection Act, 2023), the EU/UK (GDPR / UK GDPR), and the United States. Where a law gives you a specific right, the “Your rights” section below explains how to use it.
          </p>

          <h2 style={H2}>Who is responsible for your data</h2>
          <p>
            The data controller is the operator of this site (zeno.example.com). For any privacy question or to exercise a right, contact us at <a href="mailto:support@zeno.example.com" style={LINK}>support@zeno.example.com</a>. For users in India, this same contact acts as our grievance officer under the DPDP Act.
          </p>

          <h2 style={H2}>Information we collect</h2>
          <ul style={s(`margin:0;padding-left:20px;`)}>
            <li><strong>Account data</strong> — your email, name, and login credentials (passwords are stored only as a secure one-way hash). If you sign in with Google, Apple, or Microsoft, we receive your email and basic profile from that provider.</li>
            <li><strong>Expense &amp; receipt data</strong> — receipts you upload or forward, the fields we extract (vendor, amount, date, category), your notes, budgets, and related metadata.</li>
            <li><strong>Usage data</strong> — basic information about how you use the product, to keep it reliable and improve it.</li>
            <li><strong>Early-access / waitlist data</strong> — email and optional name/company if you request Area 44 access.</li>
          </ul>
          <p>
            <strong>We do not store full payment card numbers.</strong> If card digits appear on a receipt or in a note, we automatically mask them before saving, keeping at most the last 4 digits.
          </p>

          <h2 style={H2}>Why we use it, and our legal basis</h2>
          <p>For users in the EU/UK, we rely on these legal bases under the GDPR:</p>
          <ul style={s(`margin:0;padding-left:20px;`)}>
            <li><strong>To provide the service</strong> (expense tracking, receipt extraction, budgets, exports) — performance of our contract with you.</li>
            <li><strong>To secure and improve the product</strong> — our legitimate interests in a safe, working service. This includes measuring how accurately Zeno reads receipts, by comparing what it read with the corrections you make. Your documents stay in our storage for this, are never shared, and are never used to train anyone else's models; deleting a receipt or your account removes it from these measurements too.</li>
            <li><strong>To send communications you ask for</strong> and to contact early-access applicants — consent, which you can withdraw at any time.</li>
          </ul>

          <h2 style={H2}>How we protect your data</h2>
          <ul style={s(`margin:0;padding-left:20px;`)}>
            <li>All traffic is encrypted in transit (HTTPS/TLS).</li>
            <li>Receipt images are stored in <strong>private</strong> cloud storage, encrypted at rest. They are never public — the app loads them through short-lived signed links that expire.</li>
            <li>Passwords are hashed with bcrypt; we can never see your actual password.</li>
            <li>We collect only what we need, and we don’t sell your personal or financial data — ever.</li>
          </ul>

          <h2 style={H2}>Payments</h2>
          <p>
            When we charge for paid plans, payments are handled by a third-party processor (such as Stripe or Razorpay). Your card details go directly to that processor over their secure systems — Zeno never receives or stores your full card number.
          </p>

          <h2 style={H2}>Service providers we share with</h2>
          <p>
            We use a small set of processors to run Zeno: cloud hosting and database, private file storage for receipts, an AI provider to extract receipt details, and an email provider. They only receive what’s needed to do their job and are bound by their own security and privacy terms. We do not sell or rent your data to anyone.
          </p>

          <h2 style={H2}>International transfers</h2>
          <p>
            Zeno is operated from the United States, and your data may be processed there and in the regions our providers operate. Where required (for EU/UK or Indian users), we rely on appropriate safeguards such as standard contractual clauses offered by our providers.
          </p>

          <h2 style={H2}>How long we keep it</h2>
          <p>
            We keep your account and expense data for as long as your account is active. If you delete your account, we permanently erase your personal data and receipt files, except anything we’re legally required to retain for a limited period. You can delete everything yourself at any time (see below).
          </p>

          <h2 style={H2}>Your rights and choices</h2>
          <p>
            You can <strong>download all of your data</strong> or <strong>permanently delete your account</strong> yourself from <strong>Settings → Data &amp; Export</strong> inside the app. Depending on where you live, you also have the right to:
          </p>
          <ul style={s(`margin:0;padding-left:20px;`)}>
            <li>Access the data we hold about you and get a copy (data portability).</li>
            <li>Correct inaccurate data.</li>
            <li>Delete your data (“right to erasure” / “right to be forgotten”).</li>
            <li>Object to or restrict certain processing, and withdraw consent at any time.</li>
            <li>Complain to your data protection authority (in India, the Data Protection Board; in the EU/UK, your local supervisory authority).</li>
          </ul>
          <p>
            To exercise any right you can’t complete in the app, email <a href="mailto:support@zeno.example.com" style={LINK}>support@zeno.example.com</a> and we’ll respond within the timeframe your law requires.
          </p>

          <h2 style={H2}>Children</h2>
          <p>Zeno is not directed at children. We do not knowingly collect data from anyone under 18 (or the minimum age in your country). If you believe a child has given us data, contact us and we’ll remove it.</p>

          <h2 style={H2}>Changes</h2>
          <p>We may update this policy. Material changes will be reflected by the “Last updated” date above, and we’ll notify you where required.</p>

          <p style={s(`font-size:14px;color:#748587;margin-top:12px;`)}>
            This page is a practical, plain-language summary. It isn’t legal advice. Contact: <a href="mailto:support@zeno.example.com" style={{ color: '#0E8C80' }}>support@zeno.example.com</a>.
          </p>
        </div>
      </article>
    </MarketingLayout>
  );
}
