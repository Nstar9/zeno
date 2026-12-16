import { Link } from 'react-router-dom';
import { FEATURE_NAV_GROUPS, FEATURE_NAV_EXTRAS, featureHref } from '../constants/marketingFeatures';

const ICONS = {
  scan: 'M3 9a2 2 0 0 1 2-2h1.2l1-1.6h5.6l1 1.6H19a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z',
  mail: 'M4 6h16v12H4z M4 6l8 6 8-6',
  bank: 'M3 10h18M5 10V18M9 10V18M15 10V18M19 10V18M2 18h20M12 3l7 4H5z',
  edit: 'M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z',
  chat: 'M21 12a8 8 0 0 1-8 8H5l-2 2V12a8 8 0 0 1 8-8h2a8 8 0 0 1 8 8z',
  dup: 'M8 7h8v8H8z M16 9h3v8a2 2 0 0 1-2 2H9',
  score: 'M12 3l2.4 6.2L21 10l-5 4.2L17 21l-5-3.4L7 21l1-6.8L3 10l6.6-.8z',
  tag: 'M20 12l-8 8-8-8V4h8z M7 7h.01',
  tax: 'M14 2H6a2 2 0 0 0-2 2v16h12V8z M14 2v6h6M8 13h8M8 17h5',
  budget: 'M18 8a6 6 0 1 0-12 0c0 7-3 9-3 9h18s-3-2-3-9',
  export: 'M12 3v12m0 0l-4-4m4 4l4-4M4 21h16',
  chart: 'M4 20V11M10 20V5M16 20v-7M3 20h18',
  goal: 'M12 3a9 9 0 1 0 9 9 M12 7v5l3 2',
  runway: 'M4 20V11M10 20V5M16 20v-7M3 20h18',
};

function FeatureIcon({ name, accent }) {
  const d = ICONS[name] || ICONS.scan;
  return (
    <span style={{ width: 34, height: 34, borderRadius: 9, background: 'rgba(14,140,128,.1)', border: '1px solid rgba(14,140,128,.18)', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', color: accent, flexShrink: 0 }}>
      <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
        <path d={d} />
      </svg>
    </span>
  );
}

function NavItem({ item, href, onClick, accent, s, isAnchor }) {
  const inner = (
    <>
      <div style={s(`display:flex;align-items:flex-start;gap:11px;`)}>
        <FeatureIcon name={item.icon} accent={accent} />
        <div style={s(`min-width:0;`)}>
          <div style={s(`display:flex;align-items:center;gap:8px;flex-wrap:wrap;`)}>
            <span style={s(`font-weight:700;font-size:14px;color:#0C1E20;`)}>{item.title}</span>
            {item.tier && (
              <span style={s(`font:600 9px 'JetBrains Mono',monospace;letter-spacing:.06em;text-transform:uppercase;padding:3px 7px;border-radius:999px;background:${item.tier === 'Pro' ? 'rgba(14,140,128,.12)' : '#F3F7F6'};color:${item.tier === 'Pro' ? accent : '#5A6C6E'};border:1px solid ${item.tier === 'Pro' ? 'rgba(14,140,128,.22)' : 'rgba(12,30,32,.08)'};`)}>
                {item.tier}
              </span>
            )}
          </div>
          <p style={s(`font-size:12.5px;line-height:1.45;color:#5A6C6E;margin:5px 0 0;`)}>{item.desc}</p>
        </div>
      </div>
    </>
  );

  const cardStyle = s(`text-decoration:none;display:block;background:#F8FBFA;border:1px solid rgba(12,30,32,.06);border-radius:13px;padding:13px 14px;transition:border-color .15s,transform .15s;`);

  if (isAnchor) {
    return <a href={href} onClick={onClick} style={cardStyle}>{inner}</a>;
  }
  return <Link to={href} onClick={onClick} style={cardStyle}>{inner}</Link>;
}

/** Desktop mega-menu panel */
export function FeaturesDropdownPanel({ onClose, s, accent, isLanding = false }) {
  return (
    <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.08);border-radius:20px;box-shadow:0 30px 70px -28px rgba(7,33,31,.4);padding:14px 14px 12px;`)}>
      <div style={s(`display:flex;align-items:center;justify-content:space-between;padding:4px 8px 10px;`)}>
        <div style={s(`font:600 10px 'JetBrains Mono',monospace;letter-spacing:.14em;text-transform:uppercase;color:#9AA9AB;`)}>Everything Zeno offers</div>
        {isLanding ? (
          <a href="#toolkit" onClick={onClose} style={s(`font-size:12px;font-weight:600;color:${accent};text-decoration:none;`)}>Full toolkit →</a>
        ) : (
          <Link to="/features/ai-receipt-scanning" onClick={onClose} style={s(`font-size:12px;font-weight:600;color:${accent};text-decoration:none;`)}>Feature deep-dive →</Link>
        )}
      </div>

      <div style={s(`display:flex;flex-direction:column;gap:14px;max-height:min(70vh,520px);overflow-y:auto;padding:0 2px 4px;`)}>
        {FEATURE_NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <div style={s(`font:600 10px 'JetBrains Mono',monospace;letter-spacing:.1em;text-transform:uppercase;color:#748587;padding:0 6px 8px;`)}>{group.label}</div>
            <div className="mkt-features-grid" style={s(`display:grid;grid-template-columns:1fr 1fr;gap:8px;`)}>
              {group.items.map((item) => {
                const href = featureHref(item, isLanding);
                const isAnchor = href.startsWith('#');
                return (
                  <NavItem
                    key={item.title}
                    item={item}
                    href={href}
                    isAnchor={isAnchor}
                    onClick={onClose}
                    accent={accent}
                    s={s}
                  />
                );
              })}
            </div>
          </div>
        ))}
      </div>

      <div className="mkt-features-extras" style={s(`display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:12px;padding-top:12px;border-top:1px solid rgba(12,30,32,.07);`)}>
        {FEATURE_NAV_EXTRAS.map((item) => {
          const href = featureHref(item, isLanding);
          const isAnchor = href.startsWith('#');
          const pillStyle = s(`text-decoration:none;display:block;text-align:center;padding:9px 8px;border-radius:10px;background:#fff;border:1px solid rgba(12,30,32,.07);`);
          const content = (
            <>
              <div style={s(`font-weight:700;font-size:12px;color:#0C1E20;`)}>{item.title}</div>
              <div style={s(`font-size:11px;color:#748587;margin-top:3px;`)}>{item.desc}</div>
            </>
          );
          return isAnchor
            ? <a key={item.title} href={href} onClick={onClose} style={pillStyle}>{content}</a>
            : <Link key={item.title} to={href} onClick={onClose} style={pillStyle}>{content}</Link>;
        })}
      </div>
    </div>
  );
}

/** Mobile accordion section */
export function FeaturesMobileSection({ onClose, s, accent, isLanding = false, defaultOpen = false }) {
  return (
    <details open={defaultOpen || undefined} className="mkt-features-mobile" style={s(`margin:2px 6px;border:1px solid rgba(12,30,32,.08);border-radius:12px;background:#F8FBFA;flex-shrink:0;`)}>
      <summary style={s(`cursor:pointer;font-weight:700;font-size:16px;color:#0C1E20;padding:13px 14px;list-style:none;display:flex;align-items:center;justify-content:space-between;`)}>
        Features
        <span style={s(`color:${accent};font-size:20px;font-weight:400;`)}>+</span>
      </summary>
      <div style={s(`padding:0 10px 12px;display:flex;flex-direction:column;gap:8px;`)}>
        {FEATURE_NAV_GROUPS.flatMap((g) => g.items).map((item) => {
          const href = featureHref(item, isLanding);
          const isAnchor = href.startsWith('#');
          const rowStyle = s(`text-decoration:none;display:flex;align-items:center;justify-content:space-between;gap:10px;padding:11px 12px;border-radius:10px;background:#fff;border:1px solid rgba(12,30,32,.06);`);
          const inner = (
            <>
              <div>
                <div style={s(`font-weight:600;font-size:14px;color:#0C1E20;`)}>{item.title}</div>
                <div style={s(`font-size:12px;color:#748587;margin-top:2px;line-height:1.35;`)}>{item.desc}</div>
              </div>
              {item.tier && (
                <span style={s(`font:600 9px 'JetBrains Mono',monospace;text-transform:uppercase;padding:4px 8px;border-radius:999px;flex-shrink:0;background:${item.tier === 'Pro' ? 'rgba(14,140,128,.12)' : '#F3F7F6'};color:${item.tier === 'Pro' ? accent : '#5A6C6E'};`)}>{item.tier}</span>
              )}
            </>
          );
          return isAnchor
            ? <a key={item.title} href={href} onClick={onClose} style={rowStyle}>{inner}</a>
            : <Link key={item.title} to={href} onClick={onClose} style={rowStyle}>{inner}</Link>;
        })}
      </div>
    </details>
  );
}
