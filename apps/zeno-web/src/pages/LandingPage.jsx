import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { earlyAccessAPI } from "../services/api";
import { workEmailError } from "../utils/workEmail";
import SeoHead from "../components/SeoHead";
import HeroGlobeCanvas from "../components/HeroGlobeCanvas";
import { FeaturesDropdownPanel, FeaturesMobileSection } from "../components/FeaturesNavMenu";
import { LANDING_FAQ, faqPageJsonLd } from "../constants/faqs";

const FONT_CSS = `@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,400..800&family=Hanken+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600&display=swap');`;

const BASE_CSS = `*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:#FBFCFB;-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
@keyframes zTyping{0%,60%,100%{transform:translateY(0);opacity:.4}30%{transform:translateY(-4px);opacity:1}}
@keyframes zHeroPulse{0%,100%{opacity:.55;transform:scale(1)}50%{opacity:1;transform:scale(1.35)}}
@keyframes zCursor{0%,100%{opacity:1}50%{opacity:.15}}
@keyframes zFloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-13px)}}
@keyframes zFloatB{0%,100%{transform:translateY(0)}50%{transform:translateY(-20px)}}
@keyframes zBlob{0%,100%{transform:translate(0,0) scale(1)}50%{transform:translate(26px,-22px) scale(1.09)}}
@keyframes zPulse{0%{box-shadow:0 0 0 0 rgba(221,138,60,.5)}70%{box-shadow:0 0 0 11px rgba(221,138,60,0)}100%{box-shadow:0 0 0 0 rgba(221,138,60,0)}}
@keyframes zBlink{0%,100%{opacity:1}50%{opacity:.2}}
@keyframes zShine{0%{transform:translateX(-130%)}55%,100%{transform:translateX(240%)}}
@keyframes zRadar{to{transform:rotate(360deg)}}
@keyframes zPing{0%{transform:scale(.5);opacity:.85}100%{transform:scale(2.5);opacity:0}}
@keyframes zDash{to{stroke-dashoffset:-28}}
@keyframes zGlow{0%,100%{opacity:.5}50%{opacity:1}}
@keyframes zRise{0%,100%{transform:translateY(0)}50%{transform:translateY(-9px)}}
@keyframes zSweep{0%{transform:translateY(-12px);opacity:0}12%{opacity:1}88%{opacity:1}100%{transform:translateY(150px);opacity:0}}
@keyframes zRowIn{0%,18%{transform:translateY(8px);opacity:0}30%,100%{transform:translateY(0);opacity:1}}
@keyframes zSpin{to{transform:rotate(360deg)}}
@keyframes zMarquee{to{transform:translateX(-50%)}}
@keyframes zFaqIn{from{opacity:0;transform:translateY(-7px)}to{opacity:1;transform:none}}
@keyframes zInk{to{background-position:200% 0}}
@media (prefers-reduced-motion: reduce){*{animation-duration:.001ms!important;animation-iteration-count:1!important}}
[data-rm="1"] *{animation:none!important}
summary{list-style:none}
summary::-webkit-details-marker{display:none}`;

const HOVER_CSS = `[data-zh="1"]:hover{color:var(--accent) !important}
[data-zh="2"]:hover{border-color:rgba(14,140,128,.45) !important; transform:translateY(-2px) !important}
[data-zh="3"]:hover{transform:translateY(-2px) !important}
[data-zh="4"]:hover{color:var(--accent) !important}
[data-zh="5"]:hover{color:var(--accent) !important}
[data-zh="6"]:hover{transform:translateY(-2px) !important; box-shadow:0 16px 30px -10px rgba(14,140,128,.7) !important}
[data-zh="7"]:hover{transform:translateY(-2px) !important; box-shadow:0 22px 42px -12px rgba(14,140,128,.75) !important}
[data-zh="8"]:hover{transform:translateY(-2px) !important; border-color:rgba(14,140,128,.4) !important}
[data-zh="9"]:hover{gap:12px !important}
[data-zh="10"]:hover{box-shadow:0 24px 48px -28px rgba(7,33,31,.32) !important; transform:translateY(-3px) !important}
[data-zh="11"]:hover{box-shadow:0 24px 48px -28px rgba(7,33,31,.32) !important; transform:translateY(-3px) !important}
[data-zh="12"]:hover{box-shadow:0 24px 48px -28px rgba(7,33,31,.32) !important; transform:translateY(-3px) !important}
[data-zh="13"]:hover{box-shadow:0 24px 48px -28px rgba(7,33,31,.32) !important; transform:translateY(-3px) !important}
[data-zh="14"]:hover{box-shadow:0 24px 48px -28px rgba(7,33,31,.32) !important; transform:translateY(-3px) !important}
[data-zh="15"]:hover{box-shadow:0 24px 48px -28px rgba(7,33,31,.32) !important; transform:translateY(-3px) !important}
[data-zh="16"]:hover{transform:translateY(-2px) !important; box-shadow:0 22px 44px -14px rgba(94,234,212,.75) !important}
[data-zh="17"]:hover{transform:translateY(-2px) !important}
[data-zh="18"]:hover{background:rgba(255,255,255,.2) !important}
[data-zh="19"]:hover{color:var(--accent) !important}
[data-zh="20"]:hover{color:var(--accent) !important}
[data-zh="21"]:hover{color:var(--accent) !important}
[data-zh="22"]:hover{color:var(--accent) !important}
[data-zh="23"]:hover{color:var(--accent) !important}
[data-zh="24"]:hover{color:var(--accent) !important}
[data-zh="25"]:hover{color:var(--accent) !important}
[data-zh="26"]:hover{color:var(--accent) !important}
[data-zh="27"]:hover{color:var(--accent) !important}
[data-zh="28"]:hover{color:var(--accent) !important}`;

const RESPONSIVE_CSS = `.z-burger{display:none}
.z-mobile-menu{display:none}
.z-mobile-panel{max-height:calc(100dvh - 92px);overflow-y:auto;-webkit-overflow-scrolling:touch;overscroll-behavior:contain;touch-action:pan-y}
@media (max-width: 860px){
  .z-hero-grid{grid-template-columns:1fr !important;gap:44px !important}
  .z-hero-visual{min-height:auto !important;padding-bottom:8px !important}
  .z-hero-globe{opacity:.4 !important}
  .z-hero-scan-chip{position:relative !important;top:auto !important;right:auto !important;margin:14px auto 0 !important;width:fit-content !important;max-width:100%}
  .z-hero-live-badge{position:relative !important;top:auto !important;left:auto !important;transform:none !important;margin:0 auto 16px !important}
  .z-grid2{grid-template-columns:1fr !important;gap:40px !important}
  .z-grid3{grid-template-columns:1fr !important}
  .z-grid4{grid-template-columns:1fr 1fr !important}
  .z-footer-grid{grid-template-columns:1fr 1fr !important;gap:34px !important}
  .z-navlinks{display:none !important}
  .z-signin{display:none !important}
  .z-burger{display:inline-flex !important}
  .z-hero{padding:116px 0 60px !important}
  .z-sec{padding-top:78px !important;padding-bottom:78px !important}
}
@media (max-width: 460px){
  .z-grid4{grid-template-columns:1fr !important}
  .z-footer-grid{grid-template-columns:1fr !important}
  .mkt-features-grid{grid-template-columns:1fr !important}
  .mkt-features-extras{grid-template-columns:1fr 1fr !important}
}`;

const MOTION_CSS = `[data-zh]{transition:transform .25s cubic-bezier(.22,1,.36,1),box-shadow .25s cubic-bezier(.22,1,.36,1),border-color .25s ease,color .2s ease,background .25s ease,gap .25s ease}
[data-rv],[data-rvg]>*{opacity:0;transform:translateY(30px);transition:opacity .85s cubic-bezier(.22,1,.36,1),transform .85s cubic-bezier(.22,1,.36,1);transition-delay:var(--rvd,0s)}
[data-rv="l"]{transform:translateX(-36px)}
[data-rv="r"]{transform:translateX(36px)}
[data-rv="s"]{transform:translateY(24px) scale(.965)}
[data-rv="f"]{transform:none}
[data-rvg]>*:nth-child(2){transition-delay:.1s}
[data-rvg]>*:nth-child(3){transition-delay:.2s}
[data-rvg]>*:nth-child(4){transition-delay:.3s}
[data-rvg]>*:nth-child(5){transition-delay:.4s}
[data-rvg]>*:nth-child(6){transition-delay:.5s}
[data-rv].rv-in,[data-rvg].rv-in>*{opacity:1;transform:none}
.z-navbox{transition:background .45s ease,box-shadow .45s ease,border-color .45s ease}
.z-nav-scrolled{background:rgba(255,255,255,.88)!important;border-color:rgba(12,30,32,.07)!important;box-shadow:0 14px 38px -18px rgba(7,33,31,.24),0 2px 6px -2px rgba(7,33,31,.08)!important}
.z-tilt{transition:transform .55s cubic-bezier(.22,1,.36,1);transform-style:preserve-3d;will-change:transform}
.z-hero-visual{position:relative;min-height:640px;display:flex;flex-direction:column;align-items:center;justify-content:center}
.z-hero-live-badge{display:flex;align-items:center;gap:9px;background:rgba(255,255,255,.78);border:1px solid rgba(14,140,128,.28);padding:9px 16px;border-radius:999px;box-shadow:0 12px 30px -16px rgba(7,33,31,.35);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);animation:zFloat 7s ease-in-out infinite;position:absolute;top:0;left:50%;transform:translateX(-50%);z-index:3}
.z-hero-ask-card{width:min(520px,100%);border-radius:22px;background:rgba(255,255,255,.88);border:1px solid rgba(255,255,255,.95);box-shadow:0 44px 100px -40px rgba(14,140,128,.45),inset 0 1px 0 rgba(255,255,255,.9);backdrop-filter:blur(24px);-webkit-backdrop-filter:blur(24px);overflow:hidden;position:relative;z-index:2}
.z-hero-scan-chip{position:absolute;top:8px;right:0;display:flex;align-items:center;gap:10px;background:#fff;border:1px solid rgba(12,30,32,.07);border-radius:12px;padding:10px 14px;box-shadow:0 16px 30px -14px rgba(7,33,31,.3);animation:zFloatB 6s ease-in-out infinite;z-index:4;max-width:min(280px,92%)}
.z-hero-typing{display:inline-flex;align-items:center;gap:4px}
.z-hero-typing span{width:6px;height:6px;border-radius:50%;background:var(--accent);display:inline-block;animation:zTyping 1.2s ease-in-out infinite}
.z-hero-typing span:nth-child(2){animation-delay:.2s}
.z-hero-typing span:nth-child(3){animation-delay:.4s}
.z-hero-pulse{width:7px;height:7px;border-radius:50%;background:var(--accent);animation:zHeroPulse 1.8s ease-in-out infinite;flex-shrink:0}
.z-marquee{overflow:hidden;-webkit-mask-image:linear-gradient(90deg,transparent,#000 14%,#000 86%,transparent);mask-image:linear-gradient(90deg,transparent,#000 14%,#000 86%,transparent)}
.z-marquee-track{display:flex;width:max-content;animation:zMarquee 32s linear infinite}
.z-marquee:hover .z-marquee-track{animation-play-state:paused}
.z-marquee-group{display:flex;align-items:center;gap:56px;padding-right:56px;flex-shrink:0}
.z-shinebtn{position:relative;overflow:hidden}
.z-shinebtn::after{content:"";position:absolute;inset:0;background:linear-gradient(105deg,transparent 32%,rgba(255,255,255,.38) 50%,transparent 68%);transform:translateX(-130%);pointer-events:none}
.z-shinebtn:hover::after{animation:zShine 1.05s ease}
.z-ink{background:linear-gradient(100deg,#0E8C80,#16B8A6 45%,#0A6B62 80%,#0E8C80);background-size:200% 100%;-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;animation:zInk 7s linear infinite}
.z-faq{transition:border-color .3s ease,box-shadow .3s ease}
.z-faq summary span{display:inline-block;transition:transform .32s cubic-bezier(.22,1,.36,1)}
.z-faq[open]{border-color:rgba(14,140,128,.35)!important;box-shadow:0 16px 34px -24px rgba(7,33,31,.28)}
.z-faq[open] summary span{transform:rotate(45deg)}
.z-faq[open] p{animation:zFaqIn .45s cubic-bezier(.22,1,.36,1)}
@media (prefers-reduced-motion: reduce){[data-rv],[data-rvg]>*{opacity:1!important;transform:none!important;transition:none!important}.z-tilt{transition:none}}
[data-rm="1"] [data-rv],[data-rm="1"] [data-rvg]>*{opacity:1!important;transform:none!important}`;

const CSS = FONT_CSS + "\n" + BASE_CSS + "\n" + HOVER_CSS + "\n" + MOTION_CSS + "\n" + RESPONSIVE_CSS;

// Convert an inline CSS string into a React style object.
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

export default function LandingPage() {
  const accentColor = "#0E8C80";
  const reduceMotion = false;
  const [productsOpen, setProductsOpen] = useState(false);
  const openProducts = () => setProductsOpen(true);
  const closeProducts = () => setProductsOpen(false);
  const toggleProducts = () => setProductsOpen((v) => !v);

  const [featuresOpen, setFeaturesOpen] = useState(false);
  const openFeatures = () => setFeaturesOpen(true);
  const closeFeatures = () => setFeaturesOpen(false);
  const toggleFeatures = () => setFeaturesOpen((v) => !v);

  // Mobile nav menu
  const [mobileOpen, setMobileOpen] = useState(false);
  const closeMobile = () => setMobileOpen(false);

  // Early access modal
  const [eaOpen, setEaOpen] = useState(false);
  const [eaForm, setEaForm] = useState({ email: '', name: '', company: '' });
  const [eaStatus, setEaStatus] = useState('idle'); // 'idle' | 'loading' | 'success' | 'error'
  const [eaMsg, setEaMsg] = useState('');

  // Nav: transparent at top, glass card once scrolled
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 14);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  // Scroll-triggered reveals for [data-rv] singles and [data-rvg] staggered groups
  useEffect(() => {
    const els = Array.from(document.querySelectorAll('[data-rv],[data-rvg]'));
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduceMotion || reduce || !('IntersectionObserver' in window)) {
      els.forEach((el) => el.classList.add('rv-in'));
      return;
    }
    const io = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        const el = entry.target;
        io.unobserve(el);
        el.classList.add('rv-in');
        // Drop the reveal transition once done so card hovers stay snappy
        setTimeout(() => { el.removeAttribute('data-rv'); el.removeAttribute('data-rvg'); }, 1500);
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -6% 0px' });
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);

  // Count-up animation for the stats band
  useEffect(() => {
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduceMotion || reduce || !('IntersectionObserver' in window)) return;
    const io = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        const el = entry.target;
        io.unobserve(el);
        const target = parseFloat(el.dataset.count);
        const dec = parseInt(el.dataset.dec || '0', 10);
        const suffix = el.dataset.suffix || '';
        const dur = 1600;
        const t0 = performance.now();
        const tick = (now) => {
          const p = Math.min((now - t0) / dur, 1);
          const eased = 1 - Math.pow(1 - p, 4);
          el.textContent = (target * eased).toFixed(dec) + suffix;
          if (p < 1) requestAnimationFrame(tick);
        };
        requestAnimationFrame(tick);
      });
    }, { threshold: 0.5 });
    document.querySelectorAll('[data-count]').forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);

  // Subtle 3D tilt on the hero mockup (pointer devices only)
  const heroTiltRef = useRef(null);
  useEffect(() => {
    const el = heroTiltRef.current;
    if (!el || reduceMotion) return;
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    if (!window.matchMedia('(pointer: fine)').matches) return;
    let raf = 0;
    const onMove = (e) => {
      const r = el.getBoundingClientRect();
      const px = (e.clientX - r.left) / r.width - 0.5;
      const py = (e.clientY - r.top) / r.height - 0.5;
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        el.style.transform = `perspective(1100px) rotateX(${(-py * 5).toFixed(2)}deg) rotateY(${(px * 6).toFixed(2)}deg)`;
      });
    };
    const onLeave = () => {
      cancelAnimationFrame(raf);
      el.style.transform = 'perspective(1100px) rotateX(0deg) rotateY(0deg)';
    };
    el.addEventListener('pointermove', onMove);
    el.addEventListener('pointerleave', onLeave);
    return () => {
      el.removeEventListener('pointermove', onMove);
      el.removeEventListener('pointerleave', onLeave);
      cancelAnimationFrame(raf);
    };
  }, []);

  const openEarlyAccess = (e) => { e.preventDefault(); setEaOpen(true); };
  const closeEarlyAccess = () => { setEaOpen(false); setEaStatus('idle'); setEaMsg(''); setEaForm({ email: '', name: '', company: '' }); };

  const submitEarlyAccess = async (e) => {
    e.preventDefault();
    const emailErr = workEmailError(eaForm.email);
    if (emailErr) {
      setEaStatus('error');
      setEaMsg(emailErr);
      return;
    }
    if (!eaForm.company.trim()) {
      setEaStatus('error');
      setEaMsg('Company name is required for Area 44 early access.');
      return;
    }
    setEaStatus('loading');
    try {
      await earlyAccessAPI.signup({ ...eaForm, source: 'area44' });
      setEaStatus('success');
      setEaMsg('');
    } catch (err) {
      const msg = err.response?.data?.message || 'Something went wrong — please try again.';
      setEaStatus('error');
      setEaMsg(msg);
    }
  };
  return (
    <>
      <SeoHead
        title="Zeno — the AI finance team for independent businesses"
        description="Zeno reads every receipt, matches every charge, finds your deductions and what to set aside for tax — in the US and India — and closes your books every month with a reviewer's sign-off. Scanning is free, no credit card."
        path="/"
        jsonLd={faqPageJsonLd(LANDING_FAQ)}
      />
      <style>{CSS}</style>
      <div id="zeno-root" data-rm={reduceMotion ? "1" : undefined} style={s(`--accent:${accentColor};background:#FBFCFB;color:#46595B;font-family:'Hanken Grotesk',system-ui,-apple-system,sans-serif;overflow-x:hidden;position:relative;`)}>

<nav data-nav style={s(`position:fixed;top:0;left:0;right:0;z-index:60;padding:16px 24px;`)}>
  <div className={`z-navbox${scrolled ? " z-nav-scrolled" : ""}`} style={s(`max-width:1180px;margin:0 auto;background:rgba(251,252,251,.55);backdrop-filter:saturate(180%) blur(18px);-webkit-backdrop-filter:saturate(180%) blur(18px);border:1px solid rgba(12,30,32,.04);border-radius:18px;box-shadow:0 14px 38px -18px rgba(7,33,31,0),0 2px 6px -2px rgba(7,33,31,0);padding:11px 14px 11px 22px;display:flex;align-items:center;justify-content:space-between;gap:24px;`)}>
    <a href="#top" style={s(`display:flex;align-items:center;gap:11px;text-decoration:none;flex-shrink:0;`)}>
      <span style={s(`width:32px;height:32px;border-radius:9px;background:linear-gradient(145deg,#16B8A6,#0E8C80);box-shadow:0 6px 14px -6px rgba(14,140,128,.7);display:flex;align-items:center;justify-content:center;`)}>
        <svg width="19" height="19" viewBox="0 0 56 56" fill="none" stroke="#fff" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round"><path d="M17 21 H39"></path><path d="M19 31 l6 6 l13 -14"></path></svg>
      </span>
      <span style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:21px;color:#0C1E20;letter-spacing:-.02em;`)}>Zeno</span>
    </a>
    <div className="z-navlinks" style={s(`display:flex;align-items:center;gap:30px;`)}>
      <div onMouseEnter={openProducts} onMouseLeave={closeProducts} style={s(`position:relative;`)}>
        <button onClick={toggleProducts} style={s(`display:inline-flex;align-items:center;gap:6px;background:none;border:none;cursor:pointer;color:#3C4E50;font-family:inherit;font-size:15px;font-weight:500;padding:6px 2px;`)} data-zh="1">Products<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" style={s(`opacity:.6;`)}><path d="M6 9l6 6 6-6"/></svg></button>
        {productsOpen && (
          <div style={s(`position:absolute;top:100%;left:50%;transform:translateX(-50%);padding-top:14px;width:600px;z-index:80;`)}>
            <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.08);border-radius:20px;box-shadow:0 30px 70px -28px rgba(7,33,31,.4);padding:14px;`)}>
              <div style={s(`font:600 10px 'JetBrains Mono',monospace;letter-spacing:.14em;text-transform:uppercase;color:#9AA9AB;padding:6px 8px 10px;`)}>Our products</div>
              <div style={s(`display:grid;grid-template-columns:1fr 1fr;gap:10px;`)}>
                <a href="#top" onClick={closeProducts} style={s(`text-decoration:none;display:block;background:#F8FBFA;border:1px solid rgba(12,30,32,.06);border-radius:15px;padding:16px;transition:border-color .2s,transform .2s;`)} data-zh="2">
                  <div style={s(`display:flex;align-items:center;justify-content:space-between;`)}>
                    <span style={s(`width:34px;height:34px;border-radius:9px;background:linear-gradient(145deg,#16B8A6,#0E8C80);display:flex;align-items:center;justify-content:center;`)}>
                      <svg width="20" height="20" viewBox="0 0 56 56" fill="none" stroke="#fff" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round"><path d="M17 21 H39"></path><path d="M19 31 l6 6 l13 -14"></path></svg>
                    </span>
                    <span style={s(`display:inline-flex;align-items:center;gap:5px;background:#E7F6EE;color:#1F9D6B;font:600 10px 'JetBrains Mono',monospace;letter-spacing:.06em;padding:4px 9px;border-radius:999px;text-transform:uppercase;`)}><span style={s(`width:5px;height:5px;border-radius:50%;background:#1F9D6B;`)}></span>Live</span>
                  </div>
                  <div style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:17px;color:#0C1E20;margin-top:13px;`)}>Zeno</div>
                  <div style={s(`font:600 12px 'JetBrains Mono',monospace;color:var(--accent);margin-top:2px;`)}>Expense Management</div>
                  <p style={s(`font-size:13.5px;line-height:1.5;color:#5A6C6E;margin:9px 0 0;`)}>AI receipt scanning, missing-receipt catching and auto-cleanup for clean books.</p>
                </a>
              </div>
            </div>
          </div>
        )}
      </div>
      <div onMouseEnter={openFeatures} onMouseLeave={closeFeatures} style={s(`position:relative;`)}>
        <button onClick={toggleFeatures} style={s(`display:inline-flex;align-items:center;gap:6px;background:none;border:none;cursor:pointer;color:#3C4E50;font-family:inherit;font-size:15px;font-weight:500;padding:6px 2px;`)} data-zh="1">Features<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" style={s(`opacity:.6;`)}><path d="M6 9l6 6 6-6"/></svg></button>
        {featuresOpen && (
          <div style={s(`position:absolute;top:100%;left:50%;transform:translateX(-50%);padding-top:14px;width:min(720px,92vw);z-index:80;`)}>
            <FeaturesDropdownPanel onClose={closeFeatures} s={s} accent={accentColor} isLanding />
          </div>
        )}
      </div>
      <a href="#how" style={s(`color:#3C4E50;text-decoration:none;font-size:15px;font-weight:500;`)} data-zh="4">How it works</a>
      <Link to="/pricing" style={s(`color:#3C4E50;text-decoration:none;font-size:15px;font-weight:500;`)} data-zh="27">Pricing</Link>
      <Link to="/blog" style={s(`color:#3C4E50;text-decoration:none;font-size:15px;font-weight:500;`)} data-zh="28">Blog</Link>
      <a href="#faq" style={s(`color:#3C4E50;text-decoration:none;font-size:15px;font-weight:500;`)} data-zh="5">FAQ</a>
    </div>
    <div style={s(`display:flex;align-items:center;gap:16px;flex-shrink:0;`)}>
      <Link to="/login" className="z-signin" style={s(`color:#0C1E20;text-decoration:none;font-size:15px;font-weight:600;`)}>Sign in</Link>
      <Link to="/signup" className="z-shinebtn" style={s(`display:inline-flex;align-items:center;gap:8px;background:var(--accent);color:#fff;text-decoration:none;font-weight:600;font-size:15px;padding:10px 18px;border-radius:11px;box-shadow:0 10px 22px -10px rgba(14,140,128,.6);border:1px solid rgba(255,255,255,.14);transition:transform .2s,box-shadow .2s;`)} data-zh="6">Get started</Link>
      <button className="z-burger" onClick={() => setMobileOpen((v) => !v)} aria-label="Menu" style={s(`align-items:center;justify-content:center;width:40px;height:40px;border-radius:11px;background:#fff;border:1px solid rgba(12,30,32,.12);cursor:pointer;color:#0C1E20;flex-shrink:0;`)}>
        {mobileOpen
          ? <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M18 6L6 18M6 6l12 12"/></svg>
          : <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>}
      </button>
    </div>
  </div>
  {mobileOpen && (
    <div className="z-mobile-panel" style={s(`max-width:1180px;margin:10px auto 0;background:rgba(255,255,255,.97);backdrop-filter:saturate(180%) blur(18px);-webkit-backdrop-filter:saturate(180%) blur(18px);border:1px solid rgba(12,30,32,.08);border-radius:18px;box-shadow:0 20px 44px -20px rgba(7,33,31,.28);padding:10px;display:flex;flex-direction:column;gap:2px;`)}>
      <FeaturesMobileSection onClose={closeMobile} s={s} accent={accentColor} isLanding />
      <a href="#how" onClick={closeMobile} style={s(`color:#0C1E20;text-decoration:none;font-size:16px;font-weight:600;padding:13px 14px;border-radius:11px;`)}>How it works</a>
      <Link to="/pricing" onClick={closeMobile} style={s(`color:#0C1E20;text-decoration:none;font-size:16px;font-weight:600;padding:13px 14px;border-radius:11px;`)}>Pricing</Link>
      <Link to="/blog" onClick={closeMobile} style={s(`color:#0C1E20;text-decoration:none;font-size:16px;font-weight:600;padding:13px 14px;border-radius:11px;`)}>Blog</Link>
      <a href="#faq" onClick={closeMobile} style={s(`color:#0C1E20;text-decoration:none;font-size:16px;font-weight:600;padding:13px 14px;border-radius:11px;`)}>FAQ</a>
      <div style={s(`height:1px;background:rgba(12,30,32,.08);margin:6px 8px;`)}></div>
      <Link to="/login" onClick={closeMobile} style={s(`color:#0C1E20;text-decoration:none;font-size:16px;font-weight:600;padding:13px 14px;border-radius:11px;`)}>Sign in</Link>
      <Link to="/signup" onClick={closeMobile} style={s(`display:inline-flex;align-items:center;justify-content:center;gap:8px;background:var(--accent);color:#fff;text-decoration:none;font-weight:600;font-size:16px;padding:14px;border-radius:12px;margin-top:4px;`)}>Get started</Link>
    </div>
  )}
</nav>

<section id="top" className="z-hero" style={s(`position:relative;padding:152px 0 86px;overflow:hidden;scroll-margin-top:100px;background:radial-gradient(120% 90% at 78% 30%,#EAF6F4 0%,#EEF7F3 40%,#F4FAF8 100%);`)}>
  <HeroGlobeCanvas className="z-hero-globe" accentColor={accentColor} />
  <div style={s(`position:absolute;top:-20%;right:-4%;width:66%;height:82%;z-index:0;background:radial-gradient(closest-side,rgba(14,140,128,0.14),rgba(14,140,128,0) 70%);pointer-events:none;`)}></div>
  <div style={s(`position:absolute;bottom:-28%;left:-12%;width:52%;height:70%;z-index:0;background:radial-gradient(closest-side,rgba(14,140,128,0.08),rgba(14,140,128,0) 70%);pointer-events:none;`)}></div>
  <div className="z-hero-grid" style={s(`max-width:1200px;margin:0 auto;padding:0 32px;position:relative;z-index:1;display:grid;grid-template-columns:1.04fr .96fr;gap:56px;align-items:center;`)}>
    <div data-rvg>
      <div style={s(`display:inline-flex;align-items:center;gap:8px;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);color:#0A6B62;padding:7px 14px;border-radius:999px;font:600 12px/1 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>
        <span style={s(`width:6px;height:6px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 3px rgba(14,140,128,.2);`)}></span>AI finance team · US & India
      </div>
      <h1 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(46px,6vw,84px);line-height:1.02;letter-spacing:-.025em;color:#0C1E20;margin:22px 0 0;`)}>Your books, <span className="z-ink" style={s(`color:var(--accent);`)}>closed every month.</span></h1>
      <div className="z-hero-lead" style={s(`max-width:540px;margin:22px 0 0;display:flex;flex-direction:column;gap:16px;`)}>
        <p style={s(`font-size:clamp(19px,1.5vw,22px);line-height:1.35;font-weight:600;color:#0C1E20;margin:0;letter-spacing:-.01em;`)}>An AI finance team for freelancers and small businesses.</p>
        <div style={s(`display:flex;flex-direction:column;gap:10px;`)}>
          {[
            'Reads every receipt and matches every bank charge',
            'Finds your deductions and what to set aside for tax',
            'Closes your month with a reviewer\'s sign-off',
          ].map((item) => (
            <div key={item} style={s(`display:flex;align-items:center;gap:11px;font-size:clamp(16px,1.2vw,18px);line-height:1.45;color:#46595B;font-weight:500;`)}>
              <span style={s(`width:22px;height:22px;border-radius:7px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;`)}>
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg>
              </span>
              {item}
            </div>
          ))}
        </div>
        <div style={s(`display:inline-flex;align-items:center;gap:8px;width:fit-content;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);color:#0A6B62;padding:8px 14px;border-radius:999px;font:600 12px/1 'JetBrains Mono',monospace;letter-spacing:.08em;text-transform:uppercase;`)}>
          <span style={s(`width:6px;height:6px;border-radius:50%;background:var(--accent);`)}></span>
          Reviewed by a person, not just automated
        </div>
      </div>
      <div style={s(`display:flex;flex-wrap:wrap;gap:14px;margin-top:34px;`)}>
        <Link to="/signup" className="z-shinebtn" style={s(`display:inline-flex;align-items:center;gap:9px;background:var(--accent);color:#fff;text-decoration:none;font-weight:600;font-size:16px;padding:14px 26px;border-radius:13px;box-shadow:0 16px 34px -12px rgba(14,140,128,.65);border:1px solid rgba(255,255,255,.14);transition:transform .2s,box-shadow .2s;`)} data-zh="7">Start free<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg></Link>
        <a href="#how" style={s(`display:inline-flex;align-items:center;gap:9px;background:#fff;color:#0C1E20;text-decoration:none;font-weight:600;font-size:16px;padding:14px 24px;border-radius:13px;border:1px solid rgba(12,30,32,.12);box-shadow:0 1px 2px rgba(12,30,32,.05);transition:transform .2s,border-color .2s;`)} data-zh="8">See how it works</a>
      </div>
      <div style={s(`display:flex;flex-wrap:wrap;gap:10px 22px;margin-top:28px;color:#748587;font-size:14.5px;`)}>
        <span style={s(`display:inline-flex;align-items:center;gap:7px;`)}><svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="9"/><path d="M8 12l2.5 2.5L16 9"/></svg>No credit card</span>
        <span style={s(`display:inline-flex;align-items:center;gap:7px;`)}><svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="9"/><path d="M8 12l2.5 2.5L16 9"/></svg>2-minute setup</span>
        <span style={s(`display:inline-flex;align-items:center;gap:7px;`)}><svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="9"/><path d="M8 12l2.5 2.5L16 9"/></svg>Free — unlimited scanning</span>
      </div>
    </div>

    <div data-rv="s" className="z-hero-visual" style={s(`--rvd:.15s;perspective:1100px;`)}>
      <div className="z-hero-live-badge">
        <span className="z-hero-pulse"></span>
        <span style={s(`font:600 11px 'JetBrains Mono',monospace;letter-spacing:.14em;color:#0A6B62;text-transform:uppercase;`)}>Reading your books · Live</span>
      </div>

      <div ref={heroTiltRef} className="z-tilt" style={s(`width:100%;display:flex;flex-direction:column;align-items:center;position:relative;padding-top:48px;`)}>
        <div className="z-hero-ask-card" style={s(`animation:zFloat 7.5s ease-in-out infinite;`)}>
          <div style={s(`display:flex;align-items:center;justify-content:space-between;padding:18px 20px;border-bottom:1px solid rgba(12,30,32,.06);`)}>
            <div style={s(`display:flex;align-items:center;gap:12px;`)}>
              <span style={s(`width:38px;height:38px;border-radius:11px;background:linear-gradient(145deg,#16B8A6,#0E8C80);box-shadow:0 8px 18px -8px rgba(14,140,128,.8);display:inline-flex;align-items:center;justify-content:center;`)}>
                <svg width="16" height="16" viewBox="0 0 56 56" fill="none" stroke="#fff" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round"><path d="M17 21 H39"></path><path d="M19 31 l6 6 l13 -14"></path></svg>
              </span>
              <div>
                <div style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:18px;color:#0C1E20;line-height:1;`)}>Ask Zeno</div>
                <div style={s(`font-size:12px;color:#748587;margin-top:3px;`)}>Your AI finance analyst</div>
              </div>
            </div>
            <span style={s(`display:inline-flex;align-items:center;gap:6px;font:600 10px 'JetBrains Mono',monospace;letter-spacing:.1em;color:#0A6B62;text-transform:uppercase;`)}>
              <span className="z-hero-pulse" style={s(`width:6px;height:6px;`)}></span>Online
            </span>
          </div>

          <div style={s(`padding:18px 20px;display:flex;flex-direction:column;gap:13px;`)}>
            <div style={s(`align-self:flex-end;background:var(--accent);color:#fff;font-size:15px;font-weight:600;padding:12px 17px;border-radius:16px 16px 5px 16px;box-shadow:0 14px 28px -14px rgba(14,140,128,.9);max-width:88%;`)}>How much can I deduct this year?</div>

            <div style={s(`align-self:flex-start;max-width:100%;display:flex;flex-direction:column;gap:10px;`)}>
              <div style={s(`background:rgba(244,247,246,.95);color:#243B3C;font-size:15px;line-height:1.5;padding:13px 16px;border-radius:16px 16px 16px 5px;`)}>
                <b style={s(`color:#0A6B62;`)}>$4,286 in potential deductions</b> — an estimated <b style={s(`color:#0A6B62;`)}>$1,286 to set aside.</b>
              </div>
              <div style={s(`display:grid;grid-template-columns:1fr 1fr;gap:10px;`)}>
                <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.08);border-radius:13px;padding:12px 14px;box-shadow:0 10px 24px -18px rgba(7,33,31,.5);`)}>
                  <div style={s(`font:600 10px 'JetBrains Mono',monospace;letter-spacing:.12em;color:#9AA9AB;text-transform:uppercase;margin-bottom:5px;`)}>This month</div>
                  <div style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:22px;color:#0C1E20;`)}>$326.40</div>
                  <div style={s(`font-size:12px;color:var(--accent);font-weight:600;margin-top:2px;`)}>Harbor &amp; Vine · Meals</div>
                </div>
                <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.08);border-radius:13px;padding:12px 14px;box-shadow:0 10px 24px -18px rgba(7,33,31,.5);`)}>
                  <div style={s(`font:600 10px 'JetBrains Mono',monospace;letter-spacing:.12em;color:#9AA9AB;text-transform:uppercase;margin-bottom:5px;`)}>Needs receipt</div>
                  <div style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:22px;color:#0C1E20;`)}>2 charges</div>
                  <div style={s(`font-size:12px;color:#C98A2B;font-weight:600;margin-top:2px;`)}>Flagged in June</div>
                </div>
              </div>
              <div style={s(`display:flex;align-items:center;gap:6px;padding:2px 4px;`)}>
                <span className="z-hero-typing"><span></span><span></span><span></span></span>
                <span style={s(`font-size:12px;color:#748587;margin-left:4px;`)}>Zeno is pulling the two missing receipts…</span>
              </div>
            </div>

            <div style={s(`display:flex;gap:8px;flex-wrap:wrap;margin-top:2px;`)}>
              <span style={s(`font-size:13px;font-weight:600;color:#0A6B62;background:rgba(14,140,128,.1);border:1px solid rgba(14,140,128,.25);padding:8px 13px;border-radius:999px;`)}>List missing receipts</span>
              <span style={s(`font-size:13px;font-weight:600;color:#0A6B62;background:rgba(14,140,128,.1);border:1px solid rgba(14,140,128,.25);padding:8px 13px;border-radius:999px;`)}>Export for my CPA</span>
            </div>
          </div>

          <div style={s(`display:flex;align-items:center;gap:10px;margin:2px 16px 16px;padding:12px 15px;background:#fff;border:1px solid rgba(12,30,32,.1);border-radius:14px;`)}>
            <span style={s(`flex:1;font-size:15px;color:#748587;`)}>Ask about any expense…<span style={s(`display:inline-block;width:2px;height:16px;background:var(--accent);margin-left:2px;vertical-align:middle;animation:zCursor 1.1s step-end infinite;`)}></span></span>
            <span style={s(`width:34px;height:34px;border-radius:10px;background:linear-gradient(145deg,#16B8A6,#0E8C80);display:flex;align-items:center;justify-content:center;color:#fff;font-size:15px;`)}>↑</span>
          </div>
        </div>

        <div className="z-hero-scan-chip">
          <span style={s(`width:26px;height:26px;border-radius:8px;background:#E7F6EE;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;`)}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#1F9D6B" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg>
          </span>
          <div>
            <div style={s(`font-weight:700;font-size:12.5px;color:#0C1E20;line-height:1.2;`)}>Receipt scanned</div>
            <div style={s(`font-size:12px;color:#748587;margin-top:2px;`)}>Harbor &amp; Vine · <b style={s(`color:#0C1E20;`)}>$326.40</b> · Meals</div>
          </div>
        </div>
      </div>
    </div>
  </div>

  <div data-rv style={s(`max-width:1200px;margin:88px auto 0;padding:0 32px;`)}>
    <div className="z-grid4" style={s(`display:grid;grid-template-columns:repeat(4,1fr);gap:26px;border-top:1px solid rgba(12,30,32,.09);padding-top:28px;`)}>
      <div>
        <div style={s(`font:600 11.5px 'JetBrains Mono',monospace;letter-spacing:.12em;color:var(--accent);text-transform:uppercase;`)}>01 · Scan</div>
        <div style={s(`font-size:14.5px;line-height:1.5;color:#46595B;margin-top:7px;`)}>Receipts read themselves — vendor, amount, category in seconds.</div>
      </div>
      <div>
        <div style={s(`font:600 11.5px 'JetBrains Mono',monospace;letter-spacing:.12em;color:var(--accent);text-transform:uppercase;`)}>02 · Catch</div>
        <div style={s(`font-size:14.5px;line-height:1.5;color:#46595B;margin-top:7px;`)}>Every bank charge cross-checked. Missing receipts get flagged.</div>
      </div>
      <div>
        <div style={s(`font:600 11.5px 'JetBrains Mono',monospace;letter-spacing:.12em;color:var(--accent);text-transform:uppercase;`)}>03 · Close</div>
        <div style={s(`font-size:14.5px;line-height:1.5;color:#46595B;margin-top:7px;`)}>One message a month with every question in it, then a reviewer signs off.</div>
      </div>
      <div>
        <div style={s(`font:600 11.5px 'JetBrains Mono',monospace;letter-spacing:.12em;color:var(--accent);text-transform:uppercase;`)}>04 · Tax</div>
        <div style={s(`font-size:14.5px;line-height:1.5;color:#46595B;margin-top:7px;`)}>Deductions and what to set aside — US and India — with the working shown.</div>
      </div>
    </div>
  </div>
</section>

<section id="how" style={s(`scroll-margin-top:100px;background:#07201E;color:#C9DEDB;padding:118px 0;position:relative;overflow:hidden;`)}>
  <div style={s(`position:absolute;top:-120px;left:50%;transform:translateX(-50%);width:720px;height:420px;background:radial-gradient(ellipse at center,rgba(22,184,166,.18),rgba(22,184,166,0) 70%);filter:blur(20px);pointer-events:none;`)}></div>
  <div style={s(`max-width:1200px;margin:0 auto;padding:0 32px;position:relative;`)}>
    <div data-rv style={s(`max-width:720px;`)}>
      <div style={s(`display:inline-flex;align-items:center;gap:8px;background:rgba(22,184,166,.12);border:1px solid rgba(22,184,166,.25);color:#5EEAD4;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>How Zeno works</div>
      <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(34px,4.4vw,56px);line-height:1.05;letter-spacing:-.025em;color:#F2F8F7;margin:20px 0 0;`)}>Four jobs stand between you and clean books.</h2>
      <p style={s(`font-size:18px;line-height:1.55;color:#8FB0AC;max-width:560px;margin:18px 0 0;`)}>Most apps do the first one and hand you the rest. Zeno does all four, and a person signs off — so the numbers are complete, and they stop moving.</p>
    </div>
    <div data-rvg className="z-grid3" style={s(`display:grid;grid-template-columns:repeat(4,1fr);gap:20px;margin-top:54px;`)}>

      <div style={s(`background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.09);border-radius:20px;padding:28px;`)}>
        <div style={s(`display:flex;align-items:center;justify-content:space-between;`)}>
          <span style={s(`width:46px;height:46px;border-radius:13px;background:rgba(22,184,166,.14);border:1px solid rgba(22,184,166,.3);display:inline-flex;align-items:center;justify-content:center;color:#5EEAD4;`)}><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M3 9a2 2 0 0 1 2-2h1.2l1-1.6h5.6l1 1.6H19a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><circle cx="12" cy="13" r="3.2"/></svg></span>
          <span style={s(`font:600 13px 'JetBrains Mono',monospace;color:rgba(255,255,255,.32);`)}>01</span>
        </div>
        <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:23px;color:#F2F8F7;margin:20px 0 0;`)}>Scan</h3>
        <p style={s(`font-size:15.5px;line-height:1.55;color:#8FB0AC;margin:10px 0 0;`)}>Snap a photo or forward an email. The AI pulls vendor, amount, date and category back in seconds — no typing.</p>
      </div>

      <div style={s(`background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.09);border-radius:20px;padding:28px;`)}>
        <div style={s(`display:flex;align-items:center;justify-content:space-between;`)}>
          <span style={s(`width:46px;height:46px;border-radius:13px;background:rgba(22,184,166,.14);border:1px solid rgba(22,184,166,.3);display:inline-flex;align-items:center;justify-content:center;color:#5EEAD4;`)}><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M9 12a3 3 0 0 1 3-3h3.5a3 3 0 0 1 0 6H14"/><path d="M15 12a3 3 0 0 1-3 3H8.5a3 3 0 0 1 0-6H10"/></svg></span>
          <span style={s(`font:600 13px 'JetBrains Mono',monospace;color:rgba(255,255,255,.32);`)}>02</span>
        </div>
        <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:23px;color:#F2F8F7;margin:20px 0 0;`)}>Catch</h3>
        <p style={s(`font-size:15.5px;line-height:1.55;color:#8FB0AC;margin:10px 0 0;`)}>Connect your bank or card and Zeno cross-checks every charge — then flags the spending you forgot to log a receipt for.</p>
      </div>

      <div style={s(`background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.09);border-radius:20px;padding:28px;`)}>
        <div style={s(`display:flex;align-items:center;justify-content:space-between;`)}>
          <span style={s(`width:46px;height:46px;border-radius:13px;background:rgba(22,184,166,.14);border:1px solid rgba(22,184,166,.3);display:inline-flex;align-items:center;justify-content:center;color:#5EEAD4;`)}><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M12 3l1.9 4.8L18.7 9.7 13.9 11.6 12 16.4 10.1 11.6 5.3 9.7 10.1 7.8z"/><path d="M18.5 15.5l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z"/></svg></span>
          <span style={s(`font:600 13px 'JetBrains Mono',monospace;color:rgba(255,255,255,.32);`)}>03</span>
        </div>
        <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:23px;color:#F2F8F7;margin:20px 0 0;`)}>Close</h3>
        <p style={s(`font-size:15.5px;line-height:1.55;color:#8FB0AC;margin:10px 0 0;`)}>Every month Zeno finds what is missing, asks you once — one message, every question in it — and a reviewer signs off. A closed month cannot silently change.</p>
      </div>

      <div style={s(`background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.09);border-radius:20px;padding:28px;`)}>
        <div style={s(`display:flex;align-items:center;justify-content:space-between;`)}>
          <span style={s(`width:46px;height:46px;border-radius:13px;background:rgba(22,184,166,.14);border:1px solid rgba(22,184,166,.3);display:inline-flex;align-items:center;justify-content:center;color:#5EEAD4;`)}><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M21 12a8 8 0 0 1-8 8H5l-2 2V12a8 8 0 0 1 8-8h2a8 8 0 0 1 8 8z"/><path d="M9 11h.01M12.5 11h.01M16 11h.01"/></svg></span>
          <span style={s(`font:600 13px 'JetBrains Mono',monospace;color:rgba(255,255,255,.32);`)}>04</span>
        </div>
        <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:23px;color:#F2F8F7;margin:20px 0 0;`)}>Tax</h3>
        <p style={s(`font-size:15.5px;line-height:1.55;color:#8FB0AC;margin:10px 0 0;`)}>What you can deduct and what to set aside, with the working shown: Schedule C and quarterly estimates in the US; 44ADA, advance tax, TDS and GST in India.</p>
      </div>
    </div>
  </div>
</section>

<section id="features" style={s(`scroll-margin-top:100px;padding:118px 0;position:relative;`)}>
  <div className="z-grid2" style={s(`max-width:1200px;margin:0 auto;padding:0 32px;display:grid;grid-template-columns:1fr 1fr;gap:64px;align-items:center;`)}>
    <div data-rv="l" style={s(``)}>
      <div style={s(`display:inline-flex;align-items:center;gap:8px;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);color:#0A6B62;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>AI Receipt Scanning</div>
      <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(32px,3.8vw,50px);line-height:1.06;letter-spacing:-.025em;color:#0C1E20;margin:20px 0 0;`)}>Snap it, forward it, done.</h2>
      <p style={s(`font-size:18px;line-height:1.58;color:#46595B;margin:18px 0 0;max-width:480px;`)}>Drop in a photo, a PDF, or just forward the receipt email. Zeno reads it and hands back clean, structured data — vendor, amount, date and category — in seconds.</p>
      <div style={s(`display:flex;flex-direction:column;gap:13px;margin-top:26px;`)}>
        <div style={s(`display:flex;align-items:center;gap:11px;font-size:16px;color:#2C3E40;font-weight:500;`)}><span style={s(`width:22px;height:22px;border-radius:7px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg></span>Photos, PDFs &amp; email forwards</div>
        <div style={s(`display:flex;align-items:center;gap:11px;font-size:16px;color:#2C3E40;font-weight:500;`)}><span style={s(`width:22px;height:22px;border-radius:7px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg></span>90%+ extraction accuracy</div>
        <div style={s(`display:flex;align-items:center;gap:11px;font-size:16px;color:#2C3E40;font-weight:500;`)}><span style={s(`width:22px;height:22px;border-radius:7px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg></span>Auto-categorized as it lands</div>
      </div>
      <a href="#cta" style={s(`display:inline-flex;align-items:center;gap:8px;margin-top:28px;color:var(--accent);font-weight:600;font-size:16px;text-decoration:none;`)} data-zh="9">Try receipt scanning<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg></a>
    </div>
    <div data-rv="r" style={s(`--rvd:.12s;`)}>
      <div style={s(`background:#fff;border-radius:20px;border:1px solid rgba(12,30,32,.07);box-shadow:0 34px 70px -34px rgba(7,33,31,.32);padding:24px;`)}>
        <div style={s(`display:flex;gap:9px;margin-bottom:18px;`)}>
          <span style={s(`flex:1;text-align:center;background:var(--accent);color:#fff;border-radius:10px;padding:9px 0;font-weight:600;font-size:13px;`)}>Photo</span>
          <span style={s(`flex:1;text-align:center;background:#F4F7F6;color:#748587;border-radius:10px;padding:9px 0;font-weight:600;font-size:13px;`)}>PDF</span>
          <span style={s(`flex:1;text-align:center;background:#F4F7F6;color:#748587;border-radius:10px;padding:9px 0;font-weight:600;font-size:13px;`)}>Email forward</span>
        </div>
        <div style={s(`position:relative;border:1.5px dashed rgba(14,140,128,.35);background:#F8FBFA;border-radius:14px;padding:22px;display:flex;align-items:center;gap:16px;overflow:hidden;`)}>
          <div style={s(`position:absolute;inset:0;background:linear-gradient(100deg,transparent,rgba(22,184,166,.14),transparent);width:50%;animation:zShine 3.2s ease-in-out infinite;`)}></div>
          <span style={s(`width:52px;height:52px;border-radius:12px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;color:var(--accent);flex-shrink:0;`)}><svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M3 9a2 2 0 0 1 2-2h1.2l1-1.6h5.6l1 1.6H19a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><circle cx="12" cy="13" r="3.2"/></svg></span>
          <div style={s(`flex:1;`)}><div style={s(`font-weight:600;color:#0C1E20;font-size:15px;`)}>harbor-vine-receipt.jpg</div><div style={s(`font:500 12px 'JetBrains Mono',monospace;color:var(--accent);margin-top:3px;`)}>Extracting…</div></div>
        </div>
        <div style={s(`display:flex;justify-content:center;margin:14px 0;color:#C2CDCD;`)}><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 5v14M6 13l6 6 6-6"/></svg></div>
        <div style={s(`display:flex;align-items:center;gap:14px;background:#F4F7F6;border:1px solid rgba(12,30,32,.05);border-radius:13px;padding:14px 16px;`)}>
          <span style={s(`width:42px;height:42px;border-radius:11px;background:#E08A3C;display:inline-flex;align-items:center;justify-content:center;color:#fff;flex-shrink:0;`)}><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><path d="M7 11l1-5h8l1 5M5 11h14l-1 8H6z"/></svg></span>
          <div style={s(`flex:1;`)}><div style={s(`font-weight:700;color:#0C1E20;font-size:15px;`)}>Harbor &amp; Vine</div><div style={s(`display:flex;align-items:center;gap:7px;margin-top:3px;`)}><span style={s(`background:#EAF6F4;color:#0A6B62;font-weight:600;font-size:11.5px;padding:2px 8px;border-radius:999px;`)}>Meals</span><span style={s(`font:500 11px 'JetBrains Mono',monospace;color:#1F9D6B;`)}>95% confidence</span></div></div>
          <span style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:19px;color:#0C1E20;`)}>$326.40</span>
        </div>
      </div>
    </div>
  </div>
</section>

<section style={s(`background:#F3F7F6;padding:118px 0;`)}>
  <div className="z-grid2" style={s(`max-width:1200px;margin:0 auto;padding:0 32px;display:grid;grid-template-columns:1fr 1fr;gap:64px;align-items:center;`)}>
    <div data-rv="r" style={s(`--rvd:.12s;order:2;`)}>
      <div style={s(`background:#fff;border-radius:20px;border:1px solid rgba(12,30,32,.07);box-shadow:0 34px 70px -34px rgba(7,33,31,.3);padding:22px;`)}>
        <div style={s(`display:flex;align-items:center;justify-content:space-between;margin-bottom:16px;`)}>
          <div style={s(`display:flex;align-items:center;gap:9px;`)}><span style={s(`width:28px;height:28px;border-radius:8px;background:#1A3A6B;display:inline-flex;align-items:center;justify-content:center;color:#fff;font:700 12px 'JetBrains Mono',monospace;`)}>C</span><div><div style={s(`font-weight:600;font-size:13.5px;color:#0C1E20;line-height:1.1;`)}>Chase ••4291</div><div style={s(`display:flex;align-items:center;gap:5px;font:500 11px 'JetBrains Mono',monospace;color:#1F9D6B;margin-top:2px;`)}><span style={s(`width:6px;height:6px;border-radius:50%;background:#1F9D6B;`)}></span>Connected</div></div></div>
          <span style={s(`font:600 11px 'JetBrains Mono',monospace;color:#748587;background:#F4F7F6;padding:5px 10px;border-radius:999px;`)}>3 of 4 matched</span>
        </div>
        <div style={s(`display:flex;flex-direction:column;gap:9px;`)}>
          <div style={s(`display:flex;align-items:center;gap:12px;padding:11px 13px;border:1px solid rgba(12,30,32,.06);border-radius:11px;`)}><span style={s(`flex:1;font-weight:600;font-size:14px;color:#0C1E20;`)}>Adobe Inc.</span><span style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:14px;color:#0C1E20;`)}>$54.99</span><span style={s(`display:inline-flex;align-items:center;gap:5px;color:#1F9D6B;font:600 11px 'JetBrains Mono',monospace;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg>Matched</span></div>
          <div style={s(`display:flex;align-items:center;gap:12px;padding:11px 13px;border:1px solid rgba(12,30,32,.06);border-radius:11px;`)}><span style={s(`flex:1;font-weight:600;font-size:14px;color:#0C1E20;`)}>Delta Airlines</span><span style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:14px;color:#0C1E20;`)}>$420.00</span><span style={s(`display:inline-flex;align-items:center;gap:5px;color:#1F9D6B;font:600 11px 'JetBrains Mono',monospace;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg>Matched</span></div>
          <div style={s(`display:flex;align-items:center;gap:12px;padding:12px 13px;border:1.5px solid rgba(224,138,60,.45);background:#FBF2E8;border-radius:11px;`)}><span style={s(`width:9px;height:9px;border-radius:50%;background:#E08A3C;animation:zPulse 1.8s ease-out infinite;flex-shrink:0;`)}></span><span style={s(`flex:1;font-weight:600;font-size:14px;color:#0C1E20;`)}>Uber</span><span style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:14px;color:#0C1E20;`)}>$24.80</span><span style={s(`background:#E08A3C;color:#fff;font:600 11px 'JetBrains Mono',monospace;padding:5px 11px;border-radius:8px;`)}>Catch it</span></div>
          <div style={s(`display:flex;align-items:center;gap:12px;padding:11px 13px;border:1px solid rgba(12,30,32,.06);border-radius:11px;`)}><span style={s(`flex:1;font-weight:600;font-size:14px;color:#0C1E20;`)}>WeWork</span><span style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:14px;color:#0C1E20;`)}>$300.00</span><span style={s(`display:inline-flex;align-items:center;gap:5px;color:#1F9D6B;font:600 11px 'JetBrains Mono',monospace;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg>Matched</span></div>
        </div>
      </div>
    </div>
    <div data-rv="l" style={s(`order:1;`)}>
      <div style={s(`display:inline-flex;align-items:center;gap:10px;`)}>
        <span style={s(`display:inline-flex;align-items:center;gap:8px;background:#FBF2E8;border:1px solid rgba(224,138,60,.3);color:#B96A22;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.1em;text-transform:uppercase;`)}>Missing Receipt Catcher</span>
        <span style={s(`background:var(--accent);color:#fff;font:600 10px 'JetBrains Mono',monospace;letter-spacing:.08em;padding:5px 10px;border-radius:999px;text-transform:uppercase;`)}>New</span>
      </div>
      <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(32px,3.8vw,50px);line-height:1.06;letter-spacing:-.025em;color:#0C1E20;margin:20px 0 0;`)}>Catch the spending you forgot.</h2>
      <p style={s(`font-size:18px;line-height:1.58;color:#46595B;margin:18px 0 0;max-width:480px;`)}>The receipts you have are only half the story. Connect your bank or card and Zeno reconciles every charge — surfacing the expenses that never got a receipt, so nothing slips through to tax season.</p>
      <div style={s(`display:flex;flex-direction:column;gap:13px;margin-top:26px;`)}>
        <div style={s(`display:flex;align-items:center;gap:11px;font-size:16px;color:#2C3E40;font-weight:500;`)}><span style={s(`width:22px;height:22px;border-radius:7px;background:#FBF2E8;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#E08A3C" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg></span>Secure bank &amp; card connections</div>
        <div style={s(`display:flex;align-items:center;gap:11px;font-size:16px;color:#2C3E40;font-weight:500;`)}><span style={s(`width:22px;height:22px;border-radius:7px;background:#FBF2E8;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#E08A3C" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg></span>Automatic charge-to-receipt matching</div>
        <div style={s(`display:flex;align-items:center;gap:11px;font-size:16px;color:#2C3E40;font-weight:500;`)}><span style={s(`width:22px;height:22px;border-radius:7px;background:#FBF2E8;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#E08A3C" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg></span>Flags missing receipts before they cost you</div>
      </div>
    </div>
  </div>
</section>

<section style={s(`padding:118px 0;`)}>
  <div className="z-grid2" style={s(`max-width:1200px;margin:0 auto;padding:0 32px;display:grid;grid-template-columns:1fr 1fr;gap:64px;align-items:center;`)}>
    <div data-rv="l" style={s(``)}>
      <div style={s(`display:inline-flex;align-items:center;gap:8px;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);color:#0A6B62;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>Auto-cleanup</div>
      <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(32px,3.8vw,50px);line-height:1.06;letter-spacing:-.025em;color:#0C1E20;margin:20px 0 0;`)}>Data you can actually trust.</h2>
      <p style={s(`font-size:18px;line-height:1.58;color:#46595B;margin:18px 0 0;max-width:480px;`)}>Automation is only useful if the numbers are right. Zeno quietly catches duplicate receipts and flags anything the AI wasn't sure about — so you review the 5% that matters instead of all of it.</p>
      <div style={s(`display:flex;flex-direction:column;gap:13px;margin-top:26px;`)}>
        <div style={s(`display:flex;align-items:center;gap:11px;font-size:16px;color:#2C3E40;font-weight:500;`)}><span style={s(`width:22px;height:22px;border-radius:7px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg></span>Duplicate receipts caught automatically</div>
        <div style={s(`display:flex;align-items:center;gap:11px;font-size:16px;color:#2C3E40;font-weight:500;`)}><span style={s(`width:22px;height:22px;border-radius:7px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg></span>Low-confidence reads flagged for review</div>
        <div style={s(`display:flex;align-items:center;gap:11px;font-size:16px;color:#2C3E40;font-weight:500;`)}><span style={s(`width:22px;height:22px;border-radius:7px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg></span>A clean ledger, with zero babysitting</div>
      </div>
    </div>
    <div data-rv="r" style={s(`--rvd:.12s;`)}>
      <div style={s(`background:#fff;border-radius:20px;border:1px solid rgba(12,30,32,.07);box-shadow:0 34px 70px -34px rgba(7,33,31,.3);padding:22px;display:flex;flex-direction:column;gap:14px;`)}>
        <div style={s(`border:1.5px solid rgba(224,138,60,.4);background:#FBF2E8;border-radius:13px;padding:15px;`)}>
          <div style={s(`display:flex;align-items:center;gap:9px;`)}><span style={s(`width:26px;height:26px;border-radius:8px;background:#E08A3C;display:inline-flex;align-items:center;justify-content:center;color:#fff;`)}><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><rect x="8" y="8" width="11" height="11" rx="2"/><path d="M5 16V5h11"/></svg></span><span style={s(`font-weight:700;font-size:14.5px;color:#0C1E20;`)}>2 duplicate receipts found</span></div>
          <div style={s(`display:flex;gap:9px;margin-top:12px;`)}>
            <div style={s(`flex:1;background:#fff;border:1px solid rgba(12,30,32,.07);border-radius:9px;padding:10px;`)}><div style={s(`font-weight:600;font-size:13px;color:#0C1E20;`)}>Uber · $24.80</div><div style={s(`font:500 10.5px 'JetBrains Mono',monospace;color:#748587;margin-top:3px;`)}>May 22 · 2:14pm</div></div>
            <div style={s(`flex:1;background:#fff;border:1px solid rgba(12,30,32,.07);border-radius:9px;padding:10px;`)}><div style={s(`font-weight:600;font-size:13px;color:#0C1E20;`)}>Uber · $24.80</div><div style={s(`font:500 10.5px 'JetBrains Mono',monospace;color:#748587;margin-top:3px;`)}>May 22 · 2:15pm</div></div>
          </div>
          <div style={s(`margin-top:11px;text-align:right;`)}><span style={s(`display:inline-flex;align-items:center;gap:6px;background:#E08A3C;color:#fff;font-weight:600;font-size:12.5px;padding:7px 13px;border-radius:9px;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M8 7l8 0M8 12h8M8 17h5"/></svg>Merge duplicates</span></div>
        </div>
        <div style={s(`display:flex;align-items:center;gap:12px;border:1px solid rgba(12,30,32,.07);border-radius:12px;padding:13px 15px;`)}><span style={s(`width:34px;height:34px;border-radius:9px;background:#FBF2E8;display:inline-flex;align-items:center;justify-content:center;color:#E08A3C;flex-shrink:0;`)}><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 8v5M12 16.5v.5"/><circle cx="12" cy="12" r="9"/></svg></span><div style={s(`flex:1;`)}><div style={s(`font-weight:600;font-size:14px;color:#0C1E20;`)}>Vendor unclear</div><div style={s(`font:500 11px 'JetBrains Mono',monospace;color:#E08A3C;margin-top:2px;`)}>42% confidence · needs review</div></div><span style={s(`background:#F4F7F6;color:#0C1E20;font-weight:600;font-size:12.5px;padding:7px 13px;border-radius:9px;border:1px solid rgba(12,30,32,.08);`)}>Review</span></div>
        <div style={s(`display:flex;align-items:center;gap:10px;background:#E7F6EE;border-radius:12px;padding:13px 15px;`)}><span style={s(`width:28px;height:28px;border-radius:50%;background:#1F9D6B;display:inline-flex;align-items:center;justify-content:center;color:#fff;`)}><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg></span><span style={s(`font-weight:600;font-size:14px;color:#15724E;`)}>Everything else is clean &amp; verified</span></div>
      </div>
    </div>
  </div>
</section>

<section id="tax" style={s(`background:#F3F7F6;padding:118px 0;scroll-margin-top:100px;`)}>
  <div className="z-grid2" style={s(`max-width:1200px;margin:0 auto;padding:0 32px;display:grid;grid-template-columns:1fr 1fr;gap:64px;align-items:center;`)}>
    <div data-rv="l">
      <div style={s(`display:inline-flex;align-items:center;gap:10px;`)}>
        <span style={s(`display:inline-flex;align-items:center;gap:8px;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);color:#0A6B62;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>Tax-Ready Books</span>
        <span style={s(`background:var(--accent);color:#fff;font:600 10px 'JetBrains Mono',monospace;letter-spacing:.08em;padding:5px 10px;border-radius:999px;text-transform:uppercase;`)}>New</span>
      </div>
      <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(32px,3.8vw,50px);line-height:1.06;letter-spacing:-.025em;color:#0C1E20;margin:20px 0 0;`)}>Know what to set aside, before it is due.</h2>
      <p style={s(`font-size:18px;line-height:1.58;color:#46595B;margin:18px 0 0;max-width:480px;`)}>Every expense lands on its tax line the moment it is read — Schedule C in the US, the P&amp;L heads of ITR-3 in India — and your Tax page keeps a running estimate of what to put aside, in your currency, with every deadline. Your accountant gets a link to the whole year, not a shoebox.</p>
      <div style={s(`display:flex;flex-direction:column;gap:13px;margin-top:26px;`)}>
        <div style={s(`display:flex;align-items:center;gap:11px;font-size:16px;color:#2C3E40;font-weight:500;`)}><span style={s(`width:22px;height:22px;border-radius:7px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg></span>Auto-mapped to Schedule C lines</div>
        <div style={s(`display:flex;align-items:center;gap:11px;font-size:16px;color:#2C3E40;font-weight:500;`)}><span style={s(`width:22px;height:22px;border-radius:7px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg></span>Live deduction estimate on your dashboard</div>
        <div style={s(`display:flex;align-items:center;gap:11px;font-size:16px;color:#2C3E40;font-weight:500;`)}><span style={s(`width:22px;height:22px;border-radius:7px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;`)}><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg></span>The 50% meals rule, handled for you</div>
      </div>
    </div>
    <div data-rv="r" style={s(`--rvd:.12s;`)}>
      <div style={s(`background:#fff;border-radius:20px;border:1px solid rgba(12,30,32,.07);box-shadow:0 34px 70px -34px rgba(7,33,31,.3);padding:22px;display:flex;flex-direction:column;gap:12px;`)}>
        <div style={s(`position:relative;overflow:hidden;background:linear-gradient(135deg,#16B8A6,#0E8C80);border-radius:14px;padding:22px;color:#fff;`)}>
          <div style={s(`position:absolute;top:-40px;right:-40px;width:160px;height:160px;border-radius:50%;background:rgba(255,255,255,.12);filter:blur(6px);pointer-events:none;`)}></div>
          <div style={s(`font:600 10px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;opacity:.85;`)}>Estimated 2026 tax deductions</div>
          <div style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:40px;letter-spacing:-.02em;margin-top:6px;`)}>$8,214.32</div>
          <div style={s(`font-size:13.5px;opacity:.92;margin-top:4px;`)}>≈ $2,464 estimated set-aside</div>
        </div>
        <div style={s(`display:flex;align-items:center;gap:12px;padding:11px 13px;border:1px solid rgba(12,30,32,.06);border-radius:11px;`)}><span style={s(`flex:1;font-weight:600;font-size:14px;color:#0C1E20;`)}>Travel</span><span style={s(`font:600 11px 'JetBrains Mono',monospace;color:#748587;background:#F4F7F6;padding:4px 9px;border-radius:999px;`)}>Line 24a</span><span style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:14px;color:#0C1E20;min-width:76px;text-align:right;`)}>$3,634.10</span></div>
        <div style={s(`display:flex;align-items:center;gap:12px;padding:11px 13px;border:1px solid rgba(12,30,32,.06);border-radius:11px;`)}><span style={s(`flex:1;font-weight:600;font-size:14px;color:#0C1E20;`)}>Advertising</span><span style={s(`font:600 11px 'JetBrains Mono',monospace;color:#748587;background:#F4F7F6;padding:4px 9px;border-radius:999px;`)}>Line 8</span><span style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:14px;color:#0C1E20;min-width:76px;text-align:right;`)}>$2,400.00</span></div>
        <div style={s(`display:flex;align-items:center;gap:12px;padding:11px 13px;border:1.5px solid rgba(14,140,128,.35);background:#F2FAF8;border-radius:11px;`)}><span style={s(`flex:1;font-weight:600;font-size:14px;color:#0C1E20;`)}>Meals</span><span style={s(`background:var(--accent);color:#fff;font:600 10px 'JetBrains Mono',monospace;padding:4px 9px;border-radius:999px;`)}>50% applied</span><span style={s(`font:600 11px 'JetBrains Mono',monospace;color:#748587;background:#F4F7F6;padding:4px 9px;border-radius:999px;`)}>Line 24b</span><span style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:14px;color:#0C1E20;min-width:76px;text-align:right;`)}>$1,180.22</span></div>
      </div>
    </div>
  </div>
</section>

<section id="toolkit" style={s(`padding:118px 0;scroll-margin-top:100px;`)}>
  <div style={s(`max-width:1200px;margin:0 auto;padding:0 32px;`)}>
    <div data-rv style={s(`text-align:center;max-width:680px;margin:0 auto;`)}>
      <div style={s(`display:inline-flex;align-items:center;gap:8px;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);color:#0A6B62;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>Everything else</div>
      <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(32px,4vw,52px);line-height:1.05;letter-spacing:-.025em;color:#0C1E20;margin:20px 0 0;`)}>The rest of your toolkit.</h2>
      <p style={s(`font-size:18px;line-height:1.55;color:#46595B;margin:16px 0 0;`)}>Everything you'd expect from a serious expense tool — without the spreadsheet energy.</p>
    </div>
    <div data-rvg className="z-grid3" style={s(`display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin-top:52px;`)}>
      <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.07);border-radius:18px;padding:26px;`)} data-zh="10">
        <span style={s(`width:44px;height:44px;border-radius:12px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;color:var(--accent);`)}><svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.4 2.6 2.4 15.4 0 18M12 3c-2.4 2.6-2.4 15.4 0 18"/></svg></span>
        <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:19px;color:#0C1E20;margin:18px 0 0;`)}>Multi-currency</h3>
        <p style={s(`font-size:15px;line-height:1.55;color:#5A6C6E;margin:9px 0 0;`)}>20+ currencies with automatic formatting and conversion. Travel without the math.</p>
      </div>
      <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.07);border-radius:18px;padding:26px;`)} data-zh="11">
        <span style={s(`width:44px;height:44px;border-radius:12px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;color:var(--accent);`)}><svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M18 8a6 6 0 1 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/></svg></span>
        <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:19px;color:#0C1E20;margin:18px 0 0;`)}>Budgets &amp; alerts</h3>
        <p style={s(`font-size:15px;line-height:1.55;color:#5A6C6E;margin:9px 0 0;`)}>Set limits by category and get a nudge at 80%, 90% and 100% — before you overspend.</p>
      </div>
      <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.07);border-radius:18px;padding:26px;`)} data-zh="12">
        <span style={s(`width:44px;height:44px;border-radius:12px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;color:var(--accent);`)}><svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M4 20V11M10 20V5M16 20v-7M3 20h18"/></svg></span>
        <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:19px;color:#0C1E20;margin:18px 0 0;`)}>Spending analytics</h3>
        <p style={s(`font-size:15px;line-height:1.55;color:#5A6C6E;margin:9px 0 0;`)}>Interactive charts, category breakdowns and trends that show where the money actually goes.</p>
      </div>
      <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.07);border-radius:18px;padding:26px;`)} data-zh="13">
        <span style={s(`width:44px;height:44px;border-radius:12px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;color:var(--accent);`)}><svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M12 3v12m0 0l-4-4m4 4l4-4M4 21h16"/></svg></span>
        <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:19px;color:#0C1E20;margin:18px 0 0;`)}>Reports &amp; export</h3>
        <p style={s(`font-size:15px;line-height:1.55;color:#5A6C6E;margin:9px 0 0;`)}>One-click Excel, CSV and PDF exports with supporting docs. Your accountant will thank you.</p>
      </div>
      <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.07);border-radius:18px;padding:26px;`)} data-zh="14a">
        <span style={s(`width:44px;height:44px;border-radius:12px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;color:var(--accent);`)}><svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg></span>
        <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:19px;color:#0C1E20;margin:18px 0 0;`)}>Savings goals</h3>
        <p style={s(`font-size:15px;line-height:1.55;color:#5A6C6E;margin:9px 0 0;`)}>Vacation, tax reserve, emergency fund — track progress from your actual cash flow, not a guess.</p>
      </div>
      <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.07);border-radius:18px;padding:26px;`)} data-zh="14b">
        <span style={s(`width:44px;height:44px;border-radius:12px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;color:var(--accent);`)}><svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M4 20V11M10 20V5M16 20v-7M3 20h18"/></svg></span>
        <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:19px;color:#0C1E20;margin:18px 0 0;`)}>Cash runway</h3>
        <p style={s(`font-size:15px;line-height:1.55;color:#5A6C6E;margin:9px 0 0;`)}>Monthly burn, discretionary room, and tax reserve at a glance — know how long your books can breathe.</p>
      </div>
      <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.07);border-radius:18px;padding:26px;`)} data-zh="14">
        <span style={s(`width:44px;height:44px;border-radius:12px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;color:var(--accent);`)}><svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg></span>
        <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:19px;color:#0C1E20;margin:18px 0 0;`)}>Secure cloud storage</h3>
        <p style={s(`font-size:15px;line-height:1.55;color:#5A6C6E;margin:9px 0 0;`)}>Every receipt backed up with eleven-nines durability. Find any original, anytime.</p>
      </div>
      <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.07);border-radius:18px;padding:26px;`)} data-zh="15">
        <span style={s(`width:44px;height:44px;border-radius:12px;background:#EAF6F4;display:inline-flex;align-items:center;justify-content:center;color:var(--accent);`)}><svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/></svg></span>
        <h3 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:19px;color:#0C1E20;margin:18px 0 0;`)}>Smart search</h3>
        <p style={s(`font-size:15px;line-height:1.55;color:#5A6C6E;margin:9px 0 0;`)}>Find any expense by vendor, category, date or amount in seconds — with advanced filters.</p>
      </div>
    </div>
  </div>
</section>


<section style={s(`padding:88px 0;`)}>
  <div style={s(`max-width:1100px;margin:0 auto;padding:0 32px;`)}>
    <div data-rvg className="z-grid4" style={s(`display:grid;grid-template-columns:repeat(4,1fr);gap:20px;background:#fff;border:1px solid rgba(12,30,32,.07);border-radius:22px;padding:40px 28px;box-shadow:0 26px 60px -38px rgba(7,33,31,.3);`)}>
      <div style={s(`text-align:center;`)}>
        <div style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(34px,3.6vw,48px);color:var(--accent);letter-spacing:-.02em;`)} data-count="2500" data-dec="0" data-suffix="+">2500+</div>
        <div style={s(`font-size:14px;color:#748587;margin-top:6px;font-weight:500;`)}>receipts processed</div>
      </div>
      <div style={s(`text-align:center;border-left:1px solid rgba(12,30,32,.08);`)}>
        <div style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(34px,3.6vw,48px);color:var(--accent);letter-spacing:-.02em;`)} data-count="90" data-dec="0" data-suffix="%+">90%+</div>
        <div style={s(`font-size:14px;color:#748587;margin-top:6px;font-weight:500;`)}>extraction accuracy</div>
      </div>
      <div style={s(`text-align:center;border-left:1px solid rgba(12,30,32,.08);`)}>
        <div style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(34px,3.6vw,48px);color:var(--accent);letter-spacing:-.02em;`)} data-count="10" data-suffix="+">10+</div>
        <div style={s(`font-size:14px;color:#748587;margin-top:6px;font-weight:500;`)}>hours saved / month</div>
      </div>
      <div style={s(`text-align:center;border-left:1px solid rgba(12,30,32,.08);`)}>
        <div style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(34px,3.6vw,48px);color:var(--accent);letter-spacing:-.02em;`)} data-count="800" data-dec="0" data-suffix="+">800+</div>
        <div style={s(`font-size:14px;color:#748587;margin-top:6px;font-weight:500;`)}>early users</div>
      </div>
    </div>
  </div>
</section>

<section id="pricing" style={s(`scroll-margin-top:100px;padding:80px 0;background:#F3F7F6;`)}>
  <div style={s(`max-width:900px;margin:0 auto;padding:0 32px;`)}>
    <div data-rv style={s(`text-align:center;`)}>
      <div style={s(`display:inline-flex;align-items:center;gap:8px;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);color:#0A6B62;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>Pricing</div>
      <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(32px,4vw,50px);line-height:1.05;letter-spacing:-.025em;color:#0C1E20;margin:20px 0 0;`)}>Simple pricing. No surprises.</h2>
      <p style={s(`font-size:17px;line-height:1.55;color:#46595B;margin:16px auto 0;max-width:520px;`)}>Scanning is free forever — every receipt, no cap. Add Zeno Tax when you want your deductions found and your set-aside estimated. Add Zeno Books when you want the month closed for you, by a person.</p>
    </div>
    <div data-rvg className="z-grid2" style={s(`display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:44px;max-width:720px;margin-inline:auto;`)}>
      <div style={s(`background:#fff;border:1px solid rgba(12,30,32,.08);border-radius:18px;padding:28px;text-align:center;`)}>
        <div style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:22px;color:#0C1E20;`)}>Free</div>
        <div style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:42px;color:#0C1E20;margin-top:8px;`)}>$0</div>
        <p style={s(`font-size:14px;color:#748587;margin:8px 0 0;`)}>Unlimited scanning · no card required</p>
        <Link to="/signup" style={s(`display:inline-flex;margin-top:20px;color:#0C1E20;text-decoration:none;font-weight:600;font-size:15px;padding:12px 22px;border-radius:12px;border:1px solid rgba(12,30,32,.12);`)} data-zh="8">Start free</Link>
      </div>
      <div style={s(`background:#fff;border:2px solid var(--accent);border-radius:18px;padding:28px;text-align:center;box-shadow:0 20px 40px -24px rgba(14,140,128,.35);`)}>
        <div style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:22px;color:#0C1E20;`)}>Zeno Tax</div>
        <div style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:42px;color:#0C1E20;margin-top:8px;`)}>$29<span style={s(`font-size:16px;color:#748587;font-weight:500;`)}>/mo</span></div>
        <p style={s(`font-size:14px;color:#748587;margin:8px 0 0;`)}>₹499/mo in India · deductions, set-aside, bank sync, accountant link</p>
        <Link to="/pricing" style={s(`display:inline-flex;margin-top:20px;background:var(--accent);color:#fff;text-decoration:none;font-weight:700;font-size:15px;padding:12px 22px;border-radius:12px;`)} data-zh="6">See all features</Link>
      </div>
    </div>
    <p style={s(`text-align:center;margin-top:24px;font-size:15px;color:#46595B;line-height:1.55;`)}>
      <strong style={s(`color:#0C1E20;`)}>Zeno Books</strong> — your month closed by a reviewer, from $199/mo (₹1,499 in India). For eligible businesses.{' '}
      <Link to="/pricing" style={s(`color:var(--accent);font-weight:600;text-decoration:none;`)} data-zh="19">See who it fits →</Link>
    </p>
  </div>
</section>

<section id="faq" style={s(`scroll-margin-top:100px;background:#fff;padding:118px 0;`)}>
  <div style={s(`max-width:780px;margin:0 auto;padding:0 32px;`)}>
    <div data-rv style={s(`text-align:center;`)}>
      <div style={s(`display:inline-flex;align-items:center;gap:8px;background:#EAF6F4;border:1px solid rgba(14,140,128,.18);color:#0A6B62;padding:7px 14px;border-radius:999px;font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;`)}>FAQ</div>
      <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(32px,4vw,50px);line-height:1.05;letter-spacing:-.025em;color:#0C1E20;margin:20px 0 0;`)}>Questions, answered.</h2>
    </div>
    <div data-rvg style={s(`display:flex;flex-direction:column;gap:12px;margin-top:44px;`)}>
      {LANDING_FAQ.map(({ q, a }, i) => (
        <details key={q} className="z-faq" style={s(`background:#fff;border:1px solid rgba(12,30,32,.08);border-radius:14px;padding:18px 20px;`)} open={i === 0 || undefined}>
          <summary style={s(`display:flex;align-items:center;justify-content:space-between;cursor:pointer;list-style:none;font-weight:700;font-size:17px;color:#0C1E20;`)}>{q}<span style={s(`color:var(--accent);font-size:22px;font-weight:400;`)}>+</span></summary>
          <p style={s(`font-size:15.5px;line-height:1.6;color:#5A6C6E;margin:13px 0 0;`)}>{a}</p>
        </details>
      ))}
    </div>
  </div>
</section>

<section id="cta" style={s(`scroll-margin-top:100px;padding:30px 0 80px;`)}>
  <div style={s(`max-width:1120px;margin:0 auto;padding:0 32px;`)}>
    <div style={s(`position:relative;overflow:hidden;border-radius:30px;background:linear-gradient(135deg,#0E8C80,#0A6B62);box-shadow:0 40px 80px -36px rgba(10,107,98,.7);padding:80px 40px;text-align:center;`)}>
      <div style={s(`position:absolute;top:-80px;right:-40px;width:360px;height:360px;border-radius:50%;background:radial-gradient(circle,rgba(94,234,212,.3),transparent 70%);filter:blur(10px);animation:zBlob 16s ease-in-out infinite;pointer-events:none;`)}></div>
      <div style={s(`position:absolute;bottom:-100px;left:-60px;width:340px;height:340px;border-radius:50%;background:radial-gradient(circle,rgba(255,255,255,.14),transparent 70%);filter:blur(12px);animation:zBlob 20s ease-in-out infinite reverse;pointer-events:none;`)}></div>
      <div data-rv="s" style={s(`position:relative;`)}>
        <h2 style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:clamp(34px,4.6vw,60px);line-height:1.04;letter-spacing:-.025em;color:#fff;margin:0;max-width:760px;margin-inline:auto;`)}>Hand over the books. Keep the business.</h2>
        <p style={s(`font-size:18px;line-height:1.55;color:rgba(255,255,255,.85);margin:18px auto 0;max-width:520px;`)}>Start free with scanning. Add Zeno Tax when you want the numbers, and Zeno Books when you want the month closed for you.</p>
        <div style={s(`display:flex;flex-wrap:wrap;gap:14px;justify-content:center;margin-top:34px;`)}>
          <Link to="/signup" style={s(`display:inline-flex;align-items:center;gap:9px;background:#fff;color:#0A6B62;text-decoration:none;font-weight:700;font-size:16px;padding:15px 28px;border-radius:13px;box-shadow:0 16px 30px -12px rgba(7,33,31,.4);transition:transform .2s;`)} data-zh="17">Start free<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg></Link>
          <a href="mailto:support@zeno.example.com" style={s(`display:inline-flex;align-items:center;gap:9px;background:rgba(255,255,255,.12);color:#fff;text-decoration:none;font-weight:600;font-size:16px;padding:15px 26px;border-radius:13px;border:1px solid rgba(255,255,255,.35);transition:background .2s;`)} data-zh="18">Contact support</a>
        </div>
        <div style={s(`display:flex;flex-wrap:wrap;gap:10px 24px;justify-content:center;margin-top:26px;color:rgba(255,255,255,.8);font-size:14px;`)}>
          <span style={s(`display:inline-flex;align-items:center;gap:7px;`)}><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="9"/><path d="M8 12l2.5 2.5L16 9"/></svg>No credit card</span>
          <span style={s(`display:inline-flex;align-items:center;gap:7px;`)}><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="9"/><path d="M8 12l2.5 2.5L16 9"/></svg>Setup in 2 minutes</span>
          <span style={s(`display:inline-flex;align-items:center;gap:7px;`)}><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="9"/><path d="M8 12l2.5 2.5L16 9"/></svg>Cancel anytime</span>
        </div>
      </div>
    </div>
  </div>
</section>

<footer style={s(`border-top:1px solid rgba(12,30,32,.08);padding:64px 0 40px;`)}>
  <div className="z-footer-grid" style={s(`max-width:1200px;margin:0 auto;padding:0 32px;display:grid;grid-template-columns:1.6fr 1fr 1fr 1fr;gap:40px;`)}>
    <div>
      <a href="#top" style={s(`display:flex;align-items:center;gap:11px;text-decoration:none;`)}>
        <span style={s(`width:30px;height:30px;border-radius:8px;background:linear-gradient(145deg,#16B8A6,#0E8C80);display:flex;align-items:center;justify-content:center;`)}><svg width="18" height="18" viewBox="0 0 56 56" fill="none" stroke="#fff" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round"><path d="M17 21 H39"></path><path d="M19 31 l6 6 l13 -14"></path></svg></span>
        <span style={s(`font-family:'Bricolage Grotesque';font-weight:700;font-size:20px;color:#0C1E20;letter-spacing:-.02em;`)}>Zeno</span>
      </a>
      <p style={s(`font-size:15px;line-height:1.55;color:#5A6C6E;margin:16px 0 0;max-width:300px;`)}>An AI finance team for independent businesses: the books, the tax and the monthly close — with a person signing off. United States and India.</p>
      <a href="mailto:support@zeno.example.com" style={s(`display:inline-block;margin-top:16px;color:var(--accent);font-weight:600;font-size:15px;text-decoration:none;`)}>support@zeno.example.com</a>
    </div>
    <div>
      <div style={s(`font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;color:#9AA9AB;`)}>Product</div>
      <div style={s(`display:flex;flex-direction:column;gap:12px;margin-top:18px;`)}>
        <Link to="/features/ai-receipt-scanning" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)} data-zh="19">AI receipt scanning</Link>
        <Link to="/for/small-business" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)} data-zh="20">For small business</Link>
        <Link to="/pricing" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>Pricing</Link>
        <Link to="/signup" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)} data-zh="21">Get started</Link>
      </div>
    </div>
    <div>
      <div style={s(`font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;color:#9AA9AB;`)}>Resources</div>
      <div style={s(`display:flex;flex-direction:column;gap:12px;margin-top:18px;`)}>
        <Link to="/blog" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>Blog</Link>
        <Link to="/compare" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>Compare apps</Link>
        <Link to="/compare/zeno-vs-expensify" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>Zeno vs Expensify</Link>
        <Link to="/blog/expense-app-pricing-comparison-2026" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)}>Pricing comparison</Link>
      </div>
    </div>
    <div>
      <div style={s(`font:600 12px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;color:#9AA9AB;`)}>Company</div>
      <div style={s(`display:flex;flex-direction:column;gap:12px;margin-top:18px;`)}>
        <Link to="/about" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)} data-zh="22">About</Link>
        <Link to="/privacy" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)} data-zh="25">Privacy</Link>
        <Link to="/terms" style={s(`color:#46595B;text-decoration:none;font-size:15px;`)} data-zh="26">Terms</Link>
      </div>
    </div>
  </div>
  <div style={s(`max-width:1200px;margin:40px auto 0;padding:24px 32px 0;border-top:1px solid rgba(12,30,32,.07);display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px;color:#9AA9AB;font-size:13.5px;`)}>
    <span>© 2026 Zeno. All rights reserved.</span>
    <span>Made for people who'd rather not think about expenses.</span>
  </div>
</footer>

</div>

{/* ── Early Access Modal ──────────────────────────────────── */}
{eaOpen && (
  <div
    onClick={closeEarlyAccess}
    style={s(`position:fixed;inset:0;z-index:200;background:rgba(6,18,20,.72);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center;padding:24px;`)}
  >
    <div
      onClick={(e) => e.stopPropagation()}
      style={s(`background:linear-gradient(180deg,#0D2230,#091A22);border:1px solid rgba(94,234,212,.18);border-radius:22px;box-shadow:0 40px 80px -20px rgba(0,0,0,.7);padding:40px 36px;width:100%;max-width:460px;position:relative;`)}
    >
      {/* close button */}
      <button
        onClick={closeEarlyAccess}
        style={s(`position:absolute;top:16px;right:16px;background:rgba(255,255,255,.06);border:none;border-radius:8px;width:32px;height:32px;color:#7E979E;font-size:18px;cursor:pointer;display:flex;align-items:center;justify-content:center;`)}
        aria-label="Close"
      >×</button>

      {eaStatus === 'success' ? (
        <div style={s(`text-align:center;padding:20px 0;`)}>
          <div style={s(`width:56px;height:56px;border-radius:16px;background:rgba(94,234,212,.15);border:1px solid rgba(94,234,212,.3);display:flex;align-items:center;justify-content:center;margin:0 auto 20px;`)}>
            <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#5EEAD4" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg>
          </div>
          <div style={s(`font-family:'Bricolage Grotesque';font-weight:800;font-size:24px;color:#EAF4F2;margin-bottom:10px;`)}>You're on the list.</div>
          <div style={s(`font-size:15px;color:#7E979E;line-height:1.6;`)}>We'll reach out as Area 44 gets closer to launch. Thanks for the interest.</div>
          <button onClick={closeEarlyAccess} style={s(`margin-top:28px;background:#5EEAD4;color:#06222A;border:none;border-radius:12px;font-weight:700;font-size:15px;padding:12px 28px;cursor:pointer;`)}>Done</button>
        </div>
      ) : (
        <>
          <div style={s(`font:600 11px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;color:#5EEAD4;margin-bottom:12px;`)}>Area 44 · Early Access</div>
          <div style={s(`font-family:'Bricolage Grotesque';font-weight:800;font-size:26px;color:#EAF4F2;margin-bottom:8px;`)}>Get early access.</div>
          <div style={s(`font-size:14.5px;color:#7E979E;line-height:1.55;margin-bottom:28px;`)}>B2B only — use your work email (not Gmail/Outlook). We'll reach out when spots open.</div>

          <form onSubmit={submitEarlyAccess} style={s(`display:flex;flex-direction:column;gap:14px;`)}>
            <div>
              <label style={s(`display:block;font-size:13px;font-weight:600;color:#9AB0B4;margin-bottom:6px;`)}>Work email <span style={s(`color:#5EEAD4;`)}>*</span></label>
              <input
                type="email"
                required
                placeholder="you@company.com"
                value={eaForm.email}
                onChange={(e) => setEaForm((f) => ({ ...f, email: e.target.value }))}
                style={s(`width:100%;padding:11px 14px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);border-radius:10px;color:#EAF4F2;font-size:15px;outline:none;`)}
              />
            </div>
            <div>
              <label style={s(`display:block;font-size:13px;font-weight:600;color:#9AB0B4;margin-bottom:6px;`)}>Name <span style={s(`color:#4A6268;font-weight:400;`)}>optional</span></label>
              <input
                type="text"
                placeholder="Jane Doe"
                value={eaForm.name}
                onChange={(e) => setEaForm((f) => ({ ...f, name: e.target.value }))}
                style={s(`width:100%;padding:11px 14px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);border-radius:10px;color:#EAF4F2;font-size:15px;outline:none;`)}
              />
            </div>
            <div>
              <label style={s(`display:block;font-size:13px;font-weight:600;color:#9AB0B4;margin-bottom:6px;`)}>Company <span style={s(`color:#5EEAD4;`)}>*</span></label>
              <input
                type="text"
                required
                placeholder="Acme Financial"
                value={eaForm.company}
                onChange={(e) => setEaForm((f) => ({ ...f, company: e.target.value }))}
                style={s(`width:100%;padding:11px 14px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);border-radius:10px;color:#EAF4F2;font-size:15px;outline:none;`)}
              />
            </div>

            {eaStatus === 'error' && (
              <div style={s(`background:rgba(239,68,68,.1);border:1px solid rgba(239,68,68,.25);border-radius:10px;padding:11px 14px;font-size:13.5px;color:#F87171;`)}>
                {eaMsg}
              </div>
            )}

            <button
              type="submit"
              disabled={eaStatus === 'loading'}
              style={s(`margin-top:4px;background:#5EEAD4;color:#06222A;border:none;border-radius:12px;font-weight:700;font-size:15.5px;padding:13px 24px;cursor:${eaStatus === 'loading' ? 'default' : 'pointer'};opacity:${eaStatus === 'loading' ? '.7' : '1'};display:flex;align-items:center;justify-content:center;gap:8px;`)}
            >
              {eaStatus === 'loading' ? 'Submitting…' : (<>Request early access <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.3" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg></>)}
            </button>
          </form>
        </>
      )}
    </div>
  </div>
)}

    </>
  );
}
