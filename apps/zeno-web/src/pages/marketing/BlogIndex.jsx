import { Link } from 'react-router-dom';
import SeoHead from '../../components/SeoHead';
import MarketingLayout, { s, accent } from '../../components/MarketingLayout';
import { publishedBlogPosts } from './blogPosts';

export default function BlogIndex() {
  return (
    <MarketingLayout>
      <SeoHead
        title="Zeno Blog — Receipt Scanning, Expense Tracking & Tax Tips"
        description="Guides for small and medium businesses on AI receipt scanning, expense tracking, organizing receipts for taxes, and keeping books tax-ready."
        path="/blog"
      />
      <section style={s(`padding:48px 32px 90px;max-width:900px;margin:0 auto;`)}>
        <div style={s(`display:inline-flex;align-items:center;gap:8px;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);color:#0A6B62;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>Blog</div>
        <h1 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(36px,5vw,52px);line-height:1.05;color:#0C1E20;margin:18px 0 0;`)}>Guides for cleaner books</h1>
        <p style={s(`font-size:18px;line-height:1.55;color:#46595B;margin:16px 0 0;max-width:560px;`)}>Practical writing on receipt scanning, expense tracking, cash-flow planning, and tax season — without the spreadsheet lecture.</p>
        <a href="/feed.xml" style={s(`display:inline-flex;margin-top:14px;color:${accent};font-weight:600;font-size:14px;text-decoration:none;`)}>Subscribe via RSS →</a>

        <div style={s(`display:flex;flex-direction:column;gap:16px;margin-top:40px;`)}>
          {publishedBlogPosts().map((post) => (
            <Link
              key={post.slug}
              to={`/blog/${post.slug}`}
              style={s(`text-decoration:none;display:block;background:#fff;border:1px solid rgba(12,30,32,.08);border-radius:18px;padding:24px 26px;`)}
            >
              <div style={s(`font:600 11px 'JetBrains Mono',monospace;letter-spacing:.1em;text-transform:uppercase;color:${accent};`)}>{post.eyebrow} · {post.date}</div>
              <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:22px;color:#0C1E20;margin:10px 0 0;`)}>{post.title}</h2>
              <p style={s(`font-size:15px;line-height:1.55;color:#5A6C6E;margin:10px 0 0;`)}>{post.description}</p>
            </Link>
          ))}
        </div>

        <p style={s(`margin-top:36px;font-size:15px;color:#748587;`)}>
          Compare apps: <Link to="/compare" style={s(`color:${accent};font-weight:600;`)}>All comparisons</Link>
          {' · '}
          <Link to="/compare/zeno-vs-expensify" style={s(`color:${accent};font-weight:600;`)}>Zeno vs Expensify</Link>
          {' · '}
          <Link to="/blog/expense-app-pricing-comparison-2026" style={s(`color:${accent};font-weight:600;`)}>Pricing guide</Link>
        </p>
      </section>
    </MarketingLayout>
  );
}
