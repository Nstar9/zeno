import { Link } from 'react-router-dom';
import SeoHead from '../../components/SeoHead';
import MarketingLayout, { s } from '../../components/MarketingLayout';

export default function Terms() {
  return (
    <MarketingLayout>
      <SeoHead
        title="Terms of Service | Zeno"
        description="Terms of service for using Zeno AI expense management and related products on zeno.example.com."
        path="/terms"
      />

      <article style={s(`padding:48px 32px 100px;max-width:760px;margin:0 auto;`)}>
        <h1 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(32px,4vw,48px);color:#0C1E20;margin:0;`)}>Terms of Service</h1>
        <p style={s(`font-size:14px;color:#748587;margin:12px 0 0;`)}>Last updated: July 10, 2026</p>

        <div style={s(`font-size:16px;line-height:1.7;color:#46595B;margin-top:32px;display:flex;flex-direction:column;gap:20px;`)}>
          <p>
            By using Zeno at zeno.example.com (“Service”), you agree to these terms. If you do not agree, do not use the Service.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>The Service</h2>
          <p>
            Zeno provides AI-assisted receipt scanning, expense tracking, budgets, analytics, and exports. Features may change during beta. Area 44 (fraud &amp; AML) is a separate product in private development; early-access signup does not guarantee access or pricing.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>Accounts</h2>
          <p>
            You are responsible for your account credentials and for activity under your account. Provide accurate information and keep your login secure.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>Your content</h2>
          <p>
            You retain ownership of receipts and expense data you upload. You grant us a limited license to process that data solely to operate and improve the Service (including AI extraction). You represent that you have the right to upload the materials you submit.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>Acceptable use</h2>
          <p>
            Do not misuse the Service: no unauthorized access, scraping that harms availability, uploading illegal content, or using Zeno to violate others’ rights. We may suspend accounts that abuse the Service.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>AI accuracy</h2>
          <p>
            Receipt extraction is automated and may be imperfect. Confidence scores and review flags help, but you remain responsible for verifying expenses before tax filings, reimbursements, or financial decisions.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>Pricing &amp; payments</h2>
          <p>
            Zeno offers a free plan and optional paid subscriptions — <strong>Zeno Tax</strong> at $29/month (or $290/year) and <strong>Zeno Books</strong> at $199/month — as described on our{' '}
            <Link to="/pricing" style={{ color: '#0E8C80', fontWeight: 600 }}>pricing</Link> page. Free plan limits (such as AI scan quotas) apply until you upgrade. Payments are processed by Stripe; Zeno never receives or stores your full card number. You can cancel Pro anytime from Settings. Refunds are described in our{' '}
            <Link to="/refunds" style={{ color: '#0E8C80', fontWeight: 600 }}>Refund Policy</Link>.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>Cancellation &amp; deletion</h2>
          <p>
            You can export all of your data or permanently delete your account at any time from <strong>Settings → Data &amp; Export</strong>. Deleting your account erases your personal data and receipt files, as described in our <Link to="/privacy" style={{ color: '#0E8C80', fontWeight: 600 }}>Privacy Policy</Link>.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>Disclaimer</h2>
          <p>
            The Service is provided “as is” during beta. We do not warrant uninterrupted or error-free operation. To the fullest extent permitted by law, we are not liable for indirect, incidental, or consequential damages arising from use of the Service.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>Changes to these terms</h2>
          <p>
            We may update these terms as the product evolves. Material changes will be reflected by the “Last updated” date above. Continuing to use the Service after changes take effect means you accept the updated terms.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>Governing law</h2>
          <p>
            Except where your local consumer-protection law requires otherwise, these terms are governed by the laws applicable where the operator is based, without regard to conflict-of-law rules.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>Contact</h2>
          <p>
            Zeno is operated by the operator of this site. Questions: <a href="mailto:support@zeno.example.com" style={{ color: '#0E8C80', fontWeight: 600 }}>support@zeno.example.com</a>. Privacy details: <Link to="/privacy" style={{ color: '#0E8C80', fontWeight: 600 }}>Privacy Policy</Link>.
          </p>
        </div>
      </article>
    </MarketingLayout>
  );
}
