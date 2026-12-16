import { Link } from 'react-router-dom';
import SeoHead from '../../components/SeoHead';
import MarketingLayout, { s } from '../../components/MarketingLayout';

export default function Refunds() {
  return (
    <MarketingLayout>
      <SeoHead
        title="Refund Policy | Zeno"
        description="Refund and cancellation policy for Zeno Pro subscriptions on zeno.example.com."
        path="/refunds"
      />

      <article style={s(`padding:48px 32px 100px;max-width:760px;margin:0 auto;`)}>
        <h1 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(32px,4vw,48px);color:#0C1E20;margin:0;`)}>Refund Policy</h1>
        <p style={s(`font-size:14px;color:#748587;margin:12px 0 0;`)}>Last updated: July 25, 2026</p>

        <div style={s(`font-size:16px;line-height:1.7;color:#46595B;margin-top:32px;display:flex;flex-direction:column;gap:20px;`)}>
          <p>
            Zeno offers a free plan so you can try the product before paying. If you subscribe to a paid plan — <strong>Zeno Tax</strong> ($29/month or $290/year) or <strong>Zeno Books</strong> ($199/month) — this policy explains how refunds and cancellations work. Customers still on the original Zeno Pro plan at $8/month are covered by the same terms.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>7-day satisfaction guarantee</h2>
          <p>
            If Pro isn&apos;t working for you, email{' '}
            <a href="mailto:support@zeno.example.com" style={{ color: '#0E8C80', fontWeight: 600 }}>support@zeno.example.com</a>
            {' '}within <strong>7 days</strong> of your first Pro charge. Tell us what went wrong — we&apos;ll either help you fix it or issue a full refund for that first payment. No hoops.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>Cancel anytime</h2>
          <p>
            You can cancel Pro at any time from <strong>Settings → Plan &amp; billing → Manage billing</strong> (Stripe Customer Portal). When you cancel, you keep Pro until the end of your current billing period, then your account returns to the free plan. We don&apos;t charge cancellation fees.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>Renewals</h2>
          <p>
            Pro renews automatically each month until you cancel. After the first 7 days, monthly renewal charges are generally non-refundable except where required by law or at our discretion for billing errors or extended outages.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>How refunds are processed</h2>
          <p>
            Approved refunds are returned to your original payment method through Stripe. Depending on your bank, it may take 5–10 business days to appear on your statement.
          </p>

          <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:24px;color:#0C1E20;margin:12px 0 0;`)}>Contact</h2>
          <p>
            Zeno is operated by the operator of this site. Questions about billing or refunds:{' '}
            <a href="mailto:support@zeno.example.com" style={{ color: '#0E8C80', fontWeight: 600 }}>support@zeno.example.com</a>.
            See also our <Link to="/terms" style={{ color: '#0E8C80', fontWeight: 600 }}>Terms of Service</Link> and{' '}
            <Link to="/privacy" style={{ color: '#0E8C80', fontWeight: 600 }}>Privacy Policy</Link>.
          </p>
        </div>
      </article>
    </MarketingLayout>
  );
}
