import { Link } from 'react-router-dom';
import SeoHead from '../../components/SeoHead';
import MarketingLayout, { s, accent } from '../../components/MarketingLayout';

const SITE = 'https://zeno.example.com';

function formatDate(iso) {
  try {
    return new Date(iso + 'T00:00:00Z').toLocaleDateString('en-US', {
      year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC',
    });
  } catch {
    return iso;
  }
}

/** Shared article chrome for SEO content pages */
export function ArticleShell({ title, description, path, eyebrow, children, jsonLd, datePublished, dateModified, author = 'Zeno' }) {
  // When a publish date is provided, auto-build BlogPosting schema (unless caller supplied its own).
  const articleLd = jsonLd || (datePublished ? {
    '@context': 'https://schema.org',
    '@type': 'BlogPosting',
    headline: title.replace(/\s*\|\s*Zeno\s*$/, ''),
    description,
    datePublished,
    dateModified: dateModified || datePublished,
    author: { '@type': 'Organization', name: author, url: SITE },
    publisher: {
      '@type': 'Organization',
      name: 'Zeno',
      logo: { '@type': 'ImageObject', url: `${SITE}/zeno-icon-512.png` },
    },
    image: `${SITE}/og-image.png`,
    mainEntityOfPage: { '@type': 'WebPage', '@id': `${SITE}${path}` },
  } : null);

  return (
    <MarketingLayout>
      <SeoHead title={title} description={description} path={path} type={datePublished ? 'article' : 'website'} jsonLd={articleLd} />
      <article style={s(`padding:40px 32px 90px;max-width:760px;margin:0 auto;`)}>
        {eyebrow && (
          <div style={s(`display:inline-flex;align-items:center;gap:8px;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);color:#0A6B62;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>
            {eyebrow}
          </div>
        )}
        {datePublished && (
          <div style={s(`margin-top:16px;font-size:14px;color:#7C8B8D;`)}>
            By {author} · Published {formatDate(datePublished)}
          </div>
        )}
        {children}
        <div style={s(`margin-top:48px;padding:28px;background:linear-gradient(135deg,#0E8C80,#0A6B62);border-radius:20px;text-align:center;`)}>
          <p style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:22px;color:#fff;margin:0;`)}>Try Zeno free</p>
          <p style={s(`color:rgba(255,255,255,.85);margin:10px 0 0;font-size:15px;`)}>An AI finance team for independent businesses. Free plan with AI scanning. No credit card.</p>
          <Link to="/signup" style={s(`display:inline-flex;margin-top:18px;background:#fff;color:#0A6B62;text-decoration:none;font-weight:700;padding:12px 24px;border-radius:12px;`)}>Start free</Link>
        </div>
      </article>
    </MarketingLayout>
  );
}

export function H1({ children }) {
  return <h1 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(32px,4.5vw,48px);line-height:1.08;letter-spacing:-.025em;color:#0C1E20;margin:18px 0 0;`)}>{children}</h1>;
}

export function Lead({ children }) {
  return <p style={s(`font-size:18px;line-height:1.65;color:#46595B;margin:18px 0 0;`)}>{children}</p>;
}

export function H2({ children }) {
  return <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:26px;color:#0C1E20;margin:36px 0 0;`)}>{children}</h2>;
}

export function P({ children }) {
  return <p style={s(`font-size:16.5px;line-height:1.7;color:#46595B;margin:14px 0 0;`)}>{children}</p>;
}

export function Ul({ items }) {
  return (
    <ul style={s(`margin:14px 0 0;padding-left:20px;display:flex;flex-direction:column;gap:8px;`)}>
      {items.map((item) => (
        <li key={typeof item === 'string' ? item : item.key} style={s(`font-size:16px;line-height:1.6;color:#46595B;`)}>{typeof item === 'string' ? item : item.text}</li>
      ))}
    </ul>
  );
}

function cellValue(val) {
  if (val === true) return <span style={{ color: accent, fontWeight: 700 }}>✓</span>;
  if (val === false) return <span style={{ color: '#B0BEC0' }}>—</span>;
  return val;
}

export function CompareTable({ rows, otherLabel = 'Other' }) {
  return (
    <div style={s(`margin-top:24px;overflow-x:auto;border:1px solid rgba(12,30,32,.08);border-radius:14px;`)}>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 15 }}>
        <thead>
          <tr style={{ background: '#F3F7F6' }}>
            <th style={{ textAlign: 'left', padding: '14px 16px', color: '#0C1E20' }}>Feature</th>
            <th style={{ textAlign: 'left', padding: '14px 16px', color: accent }}>Zeno</th>
            <th style={{ textAlign: 'left', padding: '14px 16px', color: '#46595B' }}>{otherLabel}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.feature} style={{ borderTop: '1px solid rgba(12,30,32,.07)' }}>
              <td style={{ padding: '12px 16px', fontWeight: 600, color: '#0C1E20' }}>{r.feature}</td>
              <td style={{ padding: '12px 16px', color: '#2C3E40' }}>{cellValue(r.zeno)}</td>
              <td style={{ padding: '12px 16px', color: '#5A6C6E' }}>{cellValue(r.other)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Free vs Pro feature matrix for pricing page */
export function FeatureMatrix({ rows }) {
  return (
    <div style={s(`margin-top:24px;overflow-x:auto;border:1px solid rgba(12,30,32,.08);border-radius:14px;`)}>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 15, minWidth: 560 }}>
        <thead>
          <tr style={{ background: '#F3F7F6' }}>
            <th style={{ textAlign: 'left', padding: '14px 16px', color: '#0C1E20' }}>Feature</th>
            <th style={{ textAlign: 'center', padding: '14px 16px', color: '#46595B' }}>Free</th>
            <th style={{ textAlign: 'center', padding: '14px 16px', color: accent }}>Zeno Tax</th>
            <th style={{ textAlign: 'center', padding: '14px 16px', color: '#0C1E20' }}>Zeno Books</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.feature} style={{ borderTop: '1px solid rgba(12,30,32,.07)' }}>
              <td style={{ padding: '12px 16px', fontWeight: 600, color: '#0C1E20' }}>{r.feature}</td>
              <td style={{ padding: '12px 16px', color: '#2C3E40', textAlign: 'center' }}>{cellValue(r.free)}</td>
              <td style={{ padding: '12px 16px', color: '#2C3E40', textAlign: 'center' }}>{cellValue(r.tax)}</td>
              <td style={{ padding: '12px 16px', color: '#2C3E40', textAlign: 'center' }}>{cellValue(r.books)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export { s, accent };
