import { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { isAuthenticated } from '../utils/auth';
import { FeaturesDropdownPanel, FeaturesMobileSection } from './FeaturesNavMenu';

const FONT_CSS = `@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,400..800&family=Hanken+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600&display=swap');`;

const BASE_CSS = `*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:#FBFCFB;-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
@media (prefers-reduced-motion: reduce){*{animation-duration:.001ms!important;animation-iteration-count:1!important}}
summary{list-style:none}
summary::-webkit-details-marker{display:none}
a{color:inherit}
.mkt-burger{display:none}
@media (max-width:900px){
  .mkt-grid-2,.mkt-grid-3{grid-template-columns:1fr !important}
  .mkt-footer{grid-template-columns:1fr 1fr !important}
}
@media (max-width:860px){
  .mkt-navlinks{display:none !important}
  .mkt-signin{display:none !important}
  .mkt-burger{display:inline-flex !important}
  .mkt-mobile-panel{max-height:calc(100dvh - 92px);overflow-y:auto;-webkit-overflow-scrolling:touch;overscroll-behavior:contain;touch-action:pan-y}
}
@media (max-width:640px){
  .mkt-footer{grid-template-columns:1fr !important}
  .mkt-features-grid{grid-template-columns:1fr !important}
  .mkt-features-extras{grid-template-columns:1fr 1fr !important}
}`;

function s(css) {
  const out = {};
  String(css).split(';').forEach((rule) => {
    rule = rule.trim();
    if (!rule) return;
    const i = rule.indexOf(':');
    if (i < 0) return;
    let key = rule.slice(0, i).trim();
    const val = rule.slice(i + 1).trim();
    if (!key.startsWith('--')) key = key.replace(/-([a-z])/g, (_, c) => c.toUpperCase());
    out[key] = val;
  });
  return out;
}

const accent = '#0E8C80';

function ZenoMark({ size = 32 }) {
  return (
    <span style={s(`width:${size}px;height:${size}px;border-radius:9px;background:linear-gradient(145deg,#16B8A6,#0E8C80);box-shadow:0 6px 14px -6px rgba(14,140,128,.7);display:flex;align-items:center;justify-content:center;flex-shrink:0;`)}>
      <svg width={size * 0.6} height={size * 0.6} viewBox="0 0 56 56" fill="none" stroke="#fff" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M17 21 H39" />
        <path d="M19 31 l6 6 l13 -14" />
      </svg>
    </span>
  );
}

export default function MarketingLayout({ children, darkNav = false }) {
  const location = useLocation();
  const [productsOpen, setProductsOpen] = useState(false);
  const [featuresOpen, setFeaturesOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const closeMobile = () => setMobileOpen(false);
  const isActive = (path) => location.pathname === path;
  const loggedIn = isAuthenticated();

  return (
    <>
      <style>{FONT_CSS + '\n' + BASE_CSS}</style>
      <div style={s(`--accent:${accent};background:#FBFCFB;color:#46595B;font-family:'Hanken Grotesk',system-ui,-apple-system,sans-serif;overflow-x:hidden;min-height:100vh;`)}>
        <nav style={s(`position:sticky;top:0;left:0;right:0;z-index:60;padding:16px 24px;`)}>
          <div style={s(`max-width:1180px;margin:0 auto;background:rgba(255,255,255,.92);backdrop-filter:saturate(180%) blur(18px);-webkit-backdrop-filter:saturate(180%) blur(18px);border:1px solid rgba(12,30,32,.07);border-radius:18px;box-shadow:0 14px 38px -18px rgba(7,33,31,.24);padding:11px 14px 11px 22px;display:flex;align-items:center;justify-content:space-between;gap:24px;flex-wrap:wrap;`)}>
            <Link to="/" style={s(`display:flex;align-items:center;gap:11px;text-decoration:none;flex-shrink:0;`)}>
              <ZenoMark />
              <span style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:21px;color:#0C1E20;letter-spacing:-.02em;`)}>Zeno</span>
            </Link>

            <div className="mkt-navlinks" style={s(`display:flex;align-items:center;gap:22px;flex-wrap:wrap;`)}>
              <div
                onMouseEnter={() => setProductsOpen(true)}
                onMouseLeave={() => setProductsOpen(false)}
                style={s(`position:relative;`)}
              >
                <button
                  type="button"
                  onClick={() => setProductsOpen((v) => !v)}
                  style={s(`display:inline-flex;align-items:center;gap:6px;background:none;border:none;cursor:pointer;color:#3C4E50;font-family:inherit;font-size:15px;font-weight:500;padding:6px 2px;`)}
                >
                  Products
                  <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" style={{ opacity: 0.6 }}>
                    <path d="M6 9l6 6 6-6" />
                  </svg>
                </button>
                {productsOpen && (
                  <div style={s(`position:absolute;top:100%;left:50%;transform:translateX(-50%);padding-top:14px;width:min(560px,90vw);z-index:80;`)}>
                    <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.08);border-radius:20px;box-shadow:0 30px 70px -28px rgba(7,33,31,.4);padding:14px;display:grid;grid-template-columns:1fr 1fr;gap:10px;`)}>
                      <Link to="/" onClick={() => setProductsOpen(false)} style={s(`text-decoration:none;display:block;background:#F8FBFA;border:1px solid rgba(12,30,32,.06);border-radius:15px;padding:16px;`)}>
                        <div style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:16px;color:#0C1E20;`)}>Zeno</div>
                        <div style={s(`font:600 12px 'JetBrains Mono',monospace;color:var(--accent);margin-top:2px;`)}>Expense Management</div>
                        <p style={s(`font-size:13px;line-height:1.5;color:#5A6C6E;margin:8px 0 0;`)}>AI receipt scanning and clean books.</p>
                      </Link>
                    </div>
                  </div>
                )}
              </div>
              <div
                onMouseEnter={() => setFeaturesOpen(true)}
                onMouseLeave={() => setFeaturesOpen(false)}
                style={s(`position:relative;`)}
              >
                <button
                  type="button"
                  onClick={() => setFeaturesOpen((v) => !v)}
                  style={s(`display:inline-flex;align-items:center;gap:6px;background:none;border:none;cursor:pointer;color:${location.pathname.startsWith('/features') || location.pathname.startsWith('/blog') ? accent : '#3C4E50'};font-family:inherit;font-size:15px;font-weight:500;padding:6px 2px;`)}
                >
                  Features
                  <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" style={{ opacity: 0.6 }}>
                    <path d="M6 9l6 6 6-6" />
                  </svg>
                </button>
                {featuresOpen && (
                  <div style={s(`position:absolute;top:100%;left:50%;transform:translateX(-50%);padding-top:14px;width:min(720px,92vw);z-index:80;`)}>
                    <FeaturesDropdownPanel onClose={() => setFeaturesOpen(false)} s={s} accent={accent} />
                  </div>
                )}
              </div>
              <Link to="/for/small-business" style={s(`color:${location.pathname.startsWith('/for/small-business') || location.pathname.startsWith('/for/freelancers') ? accent : '#3C4E50'};text-decoration:none;font-size:15px;font-weight:500;`)}>For small business</Link>
              <Link to="/blog" style={s(`color:${location.pathname.startsWith('/blog') ? accent : '#3C4E50'};text-decoration:none;font-size:15px;font-weight:500;`)}>Blog</Link>
              <Link to="/compare" style={s(`color:${location.pathname.startsWith('/compare') ? accent : '#3C4E50'};text-decoration:none;font-size:15px;font-weight:500;`)}>Compare</Link>
              <Link to="/pricing" style={s(`color:${isActive('/pricing') ? accent : '#3C4E50'};text-decoration:none;font-size:15px;font-weight:500;`)}>Pricing</Link>
              <Link to="/about" style={s(`color:${isActive('/about') ? accent : '#3C4E50'};text-decoration:none;font-size:15px;font-weight:500;`)}>About</Link>
            </div>

            <div style={s(`display:flex;align-items:center;gap:16px;flex-shrink:0;`)}>
              {loggedIn ? (
                <>
                  <Link to="/dashboard" className="mkt-signin" style={s(`color:#0C1E20;text-decoration:none;font-size:15px;font-weight:600;`)}>Dashboard</Link>
                  <Link to="/settings" style={s(`display:inline-flex;align-items:center;gap:8px;background:var(--accent);color:#fff;text-decoration:none;font-weight:600;font-size:15px;padding:10px 18px;border-radius:11px;box-shadow:0 10px 22px -10px rgba(14,140,128,.6);`)}>Settings</Link>
                </>
              ) : (
                <>
                  <Link to="/login" className="mkt-signin" style={s(`color:#0C1E20;text-decoration:none;font-size:15px;font-weight:600;`)}>Sign in</Link>
                  <Link to="/signup" style={s(`display:inline-flex;align-items:center;gap:8px;background:var(--accent);color:#fff;text-decoration:none;font-weight:600;font-size:15px;padding:10px 18px;border-radius:11px;box-shadow:0 10px 22px -10px rgba(14,140,128,.6);`)}>Get started</Link>
                </>
              )}
              <button className="mkt-burger" onClick={() => setMobileOpen((v) => !v)} aria-label="Menu" style={s(`align-items:center;justify-content:center;width:40px;height:40px;border-radius:11px;background:#fff;border:1px solid rgba(12,30,32,.12);cursor:pointer;color:#0C1E20;flex-shrink:0;`)}>
                {mobileOpen
                  ? <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M18 6L6 18M6 6l12 12"/></svg>
                  : <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>}
              </button>
            </div>
          </div>
          {mobileOpen && (
            <div className="mkt-mobile-panel" style={s(`max-width:1180px;margin:10px auto 0;background:rgba(255,255,255,.97);backdrop-filter:saturate(180%) blur(18px);-webkit-backdrop-filter:saturate(180%) blur(18px);border:1px solid rgba(12,30,32,.08);border-radius:18px;box-shadow:0 20px 44px -20px rgba(7,33,31,.28);padding:10px;display:flex;flex-direction:column;gap:2px;`)}>
              <FeaturesMobileSection onClose={closeMobile} s={s} accent={accent} />
              <Link to="/for/small-business" onClick={closeMobile} style={s(`color:#0C1E20;text-decoration:none;font-size:16px;font-weight:600;padding:13px 14px;border-radius:11px;`)}>For small business</Link>
              <Link to="/blog" onClick={closeMobile} style={s(`color:#0C1E20;text-decoration:none;font-size:16px;font-weight:600;padding:13px 14px;border-radius:11px;`)}>Blog</Link>
              <Link to="/compare" onClick={closeMobile} style={s(`color:#0C1E20;text-decoration:none;font-size:16px;font-weight:600;padding:13px 14px;border-radius:11px;`)}>Compare</Link>
              <Link to="/pricing" onClick={closeMobile} style={s(`color:#0C1E20;text-decoration:none;font-size:16px;font-weight:600;padding:13px 14px;border-radius:11px;`)}>Pricing</Link>
              <Link to="/about" onClick={closeMobile} style={s(`color:#0C1E20;text-decoration:none;font-size:16px;font-weight:600;padding:13px 14px;border-radius:11px;`)}>About</Link>
              <div style={s(`height:1px;background:rgba(12,30,32,.08);margin:6px 8px;`)}></div>
              {loggedIn ? (
                <>
                  <Link to="/dashboard" onClick={closeMobile} style={s(`color:#0C1E20;text-decoration:none;font-size:16px;font-weight:600;padding:13px 14px;border-radius:11px;`)}>Dashboard</Link>
                  <Link to="/settings" onClick={closeMobile} style={s(`display:inline-flex;align-items:center;justify-content:center;gap:8px;background:var(--accent);color:#fff;text-decoration:none;font-weight:600;font-size:16px;padding:14px;border-radius:12px;margin-top:4px;`)}>Settings</Link>
                </>
              ) : (
                <>
                  <Link to="/login" onClick={closeMobile} style={s(`color:#0C1E20;text-decoration:none;font-size:16px;font-weight:600;padding:13px 14px;border-radius:11px;`)}>Sign in</Link>
                  <Link to="/signup" onClick={closeMobile} style={s(`display:inline-flex;align-items:center;justify-content:center;gap:8px;background:var(--accent);color:#fff;text-decoration:none;font-weight:600;font-size:16px;padding:14px;border-radius:12px;margin-top:4px;`)}>Get started</Link>
                </>
              )}
            </div>
          )}
        </nav>

        <main>{children}</main>

        <footer style={s(`border-top:1px solid rgba(12,30,32,.08);padding:64px 0 40px;margin-top:40px;`)}>
          <div className="mkt-footer" style={s(`max-width:1200px;margin:0 auto;padding:0 32px;display:grid;grid-template-columns:1.6fr 1fr 1fr 1fr;gap:40px;`)}>
            <div>
              <Link to="/" style={s(`display:flex;align-items:center;gap:11px;text-decoration:none;`)}>
                <ZenoMark size={30} />
                <span style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:20px;color:#0C1E20;`)}>Zeno</span>
              </Link>
              <p style={s(`font-size:15px;line-height:1.55;color:#5A6C6E;margin:16px 0 0;max-width:300px;`)}>
                An AI finance team for independent businesses — reads receipts, matches charges, finds your tax numbers, and closes the month with a person signing off. United States and India.
              </p>
              <a href="mailto:support@zeno.example.com" style={s(`display:inline-block;margin-top:16px;color:var(--accent);font-weight:600;font-size:15px;text-decoration:none;`)}>support@zeno.example.com</a>
            </div>
            <div>
              <div style={s(`font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;color:#9AA9AB;`)}>Product</div>
              <div style={s(`display:flex;flex-direction:column;gap:12px;margin-top:18px;`)}>
                <Link to="/features/ai-receipt-scanning" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>AI receipt scanning</Link>
                <Link to="/for/small-business" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>For small business</Link>
                <Link to="/pricing" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>Pricing</Link>
                <Link to="/signup" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>Get started</Link>
              </div>
            </div>
            <div>
              <div style={s(`font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;color:#9AA9AB;`)}>Resources</div>
              <div style={s(`display:flex;flex-direction:column;gap:12px;margin-top:18px;`)}>
                <Link to="/blog" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>Blog</Link>
                <Link to="/compare" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>Compare apps</Link>
                <Link to="/compare/zeno-vs-expensify" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>Zeno vs Expensify</Link>
                <Link to="/compare/zeno-vs-quickbooks" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>Zeno vs QuickBooks</Link>
                <Link to="/blog/expense-app-pricing-comparison-2026" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>Pricing comparison</Link>
              </div>
            </div>
            <div>
              <div style={s(`font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;color:#9AA9AB;`)}>Company</div>
              <div style={s(`display:flex;flex-direction:column;gap:12px;margin-top:18px;`)}>
                <Link to="/about" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>About</Link>
                <Link to="/privacy" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>Privacy</Link>
                <Link to="/terms" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>Terms</Link>
                <Link to="/refunds" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>Refunds</Link>
              </div>
            </div>
          </div>
          <div style={s(`max-width:1200px;margin:40px auto 0;padding:24px 32px 0;border-top:1px solid rgba(12,30,32,.07);display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px;color:#9AA9AB;font-size:13.5px;`)}>
            <span>© {new Date().getFullYear()} Zeno. All rights reserved.</span>
            <span>Made for people who'd rather not think about expenses.</span>
          </div>
        </footer>
      </div>
    </>
  );
}

export { s, accent, ZenoMark };
