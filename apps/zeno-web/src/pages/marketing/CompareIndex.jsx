import { Link } from 'react-router-dom';
import SeoHead from '../../components/SeoHead';
import MarketingLayout, { s, accent } from '../../components/MarketingLayout';
import { COMPARISONS, COMPETITOR_PRICING } from './pricingData';

const breadcrumbLd = {
  '@context': 'https://schema.org',
  '@type': 'BreadcrumbList',
  itemListElement: [
    { '@type': 'ListItem', position: 1, name: 'Home', item: 'https://zeno.example.com/' },
    { '@type': 'ListItem', position: 2, name: 'Compare', item: 'https://zeno.example.com/compare' },
  ],
};

export default function CompareIndex() {
  return (
    <MarketingLayout>
      <SeoHead
        title="Compare Zeno vs Expensify, Shoeboxed, QuickBooks & More"
        description="See how Zeno compares to Expensify, Shoeboxed, QuickBooks, and FreshBooks on pricing, AI receipt scanning, and freelancer features. Free plan, Zeno Tax at $29/mo."
        path="/compare"
        jsonLd={breadcrumbLd}
      />

      <section style={s(`padding:48px 32px 90px;max-width:960px;margin:0 auto;`)}>
        <div style={s(`text-align:center;max-width:640px;margin:0 auto;`)}>
          <div style={s(`display:inline-flex;align-items:center;gap:8px;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);color:#0A6B62;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>
            Compare
          </div>
          <h1 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(36px,5vw,52px);line-height:1.05;color:#0C1E20;margin:20px 0 0;`)}>
            How Zeno stacks up
          </h1>
          <p style={s(`font-size:18px;line-height:1.55;color:#46595B;margin:18px 0 0;`)}>
            Honest comparisons for freelancers choosing between receipt scanners and expense apps. Zeno starts free — Zeno Tax is $29/mo.
          </p>
        </div>

        <div style={s(`display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px;margin-top:44px;`)}>
          {COMPARISONS.map((c) => (
            <Link
              key={c.slug}
              to={`/compare/${c.slug}`}
              style={s(`text-decoration:none;display:block;background:#fff;border:1px solid rgba(12,30,32,.08);border-radius:18px;padding:24px 26px;transition:box-shadow .2s;`)}
            >
              <div style={s(`font:600 11px 'JetBrains Mono',monospace;letter-spacing:.1em;text-transform:uppercase;color:${accent};`)}>
                vs {c.competitor}
              </div>
              <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:22px;color:#0C1E20;margin:10px 0 0;`)}>{c.title}</h2>
              <p style={s(`font-size:15px;line-height:1.55;color:#5A6C6E;margin:10px 0 0;`)}>{c.description}</p>
            </Link>
          ))}
        </div>

        <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:28px;color:#0C1E20;margin:56px 0 0;text-align:center;`)}>
          Pricing at a glance
        </h2>
        <p style={s(`text-align:center;font-size:14px;color:#748587;margin:10px 0 0;`)}>
          Approximate public pricing — verify on each vendor&apos;s site.
        </p>
        <div style={s(`margin-top:24px;overflow-x:auto;border:1px solid rgba(12,30,32,.08);border-radius:14px;`)}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 15 }}>
            <thead>
              <tr style={{ background: '#F3F7F6' }}>
                <th style={{ textAlign: 'left', padding: '14px 16px', color: '#0C1E20' }}>App</th>
                <th style={{ textAlign: 'left', padding: '14px 16px', color: '#0C1E20' }}>Free tier</th>
                <th style={{ textAlign: 'left', padding: '14px 16px', color: '#0C1E20' }}>Paid</th>
                <th style={{ textAlign: 'left', padding: '14px 16px', color: '#46595B' }}>Best for</th>
              </tr>
            </thead>
            <tbody>
              {COMPETITOR_PRICING.map((row) => (
                <tr key={row.name} style={{ borderTop: '1px solid rgba(12,30,32,.07)', background: row.highlight ? 'rgba(14,140,128,.04)' : undefined }}>
                  <td style={{ padding: '12px 16px', fontWeight: row.highlight ? 700 : 600, color: row.highlight ? accent : '#0C1E20' }}>{row.name}</td>
                  <td style={{ padding: '12px 16px', color: '#2C3E40' }}>{row.free}</td>
                  <td style={{ padding: '12px 16px', color: '#2C3E40' }}>{row.paid}</td>
                  <td style={{ padding: '12px 16px', color: '#5A6C6E' }}>{row.bestFor}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <p style={s(`text-align:center;margin-top:36px;font-size:15px;color:#748587;`)}>
          Ready to try Zeno? <Link to="/signup" style={s(`color:${accent};font-weight:600;`)}>Start free</Link>
          {' · '}
          <Link to="/pricing" style={s(`color:${accent};font-weight:600;`)}>See full pricing</Link>
        </p>
      </section>
    </MarketingLayout>
  );
}
