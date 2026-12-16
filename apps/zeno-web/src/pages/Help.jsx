import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { PageHeader, ScreenWrap } from '../components/console/ui';
import { cardBase } from '../components/console/styles';
import { HELP_FAQ } from '../constants/faqs';

export default function Help() {
  const navigate = useNavigate();
  const [open, setOpen] = useState(0);

  return (
    <ScreenWrap width={760}>
      <PageHeader title="Help" subtitle="Answers to the most common questions — or ask Zeno directly." />

      <div style={{ ...cardBase, marginTop: 22, overflow: 'hidden' }}>
        {HELP_FAQ.map((f, i) => (
          <div key={f.q} style={{ padding: '15px 20px', borderBottom: '1px solid var(--line2)' }}>
            <button type="button" onClick={() => setOpen(open === i ? -1 : i)} style={{ display: 'flex', alignItems: 'center', gap: 12, width: '100%', background: 'none', border: 'none', padding: 0, cursor: 'pointer', textAlign: 'left', fontFamily: 'inherit' }}>
              <span style={{ flex: 1, fontWeight: 600, fontSize: 13.5, color: 'var(--txt)' }}>{f.q}</span>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--mut)" strokeWidth="2" strokeLinecap="round" style={{ transform: `rotate(${open === i ? 180 : 0}deg)`, transition: 'transform .18s', flexShrink: 0 }}><path d="M6 9l6 6 6-6" /></svg>
            </button>
            {open === i && <p style={{ margin: '10px 0 0', fontSize: 13, lineHeight: 1.6, color: 'var(--sub)' }}>{f.a}</p>}
          </div>
        ))}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14, marginTop: 14 }}>
        <button type="button" onClick={() => navigate('/ask')} className="zc-hoverbd-acc" style={{ background: 'linear-gradient(140deg,rgba(45,212,191,.1),rgba(14,140,128,.05))', border: '1px solid var(--accBd)', borderRadius: 14, padding: '16px 18px', textAlign: 'left', fontFamily: 'inherit', cursor: 'pointer' }}>
          <div style={{ fontWeight: 700, fontSize: 13.5, color: 'var(--txt)' }}>Ask Zeno instead</div>
          <div style={{ fontSize: 12.5, color: 'var(--sub)', marginTop: 4 }}>It knows your books — usually the fastest answer.</div>
        </button>
        <div style={{ ...cardBase, padding: '16px 18px' }}>
          <div style={{ fontWeight: 700, fontSize: 13.5, color: 'var(--txt)' }}>Email support</div>
          <div style={{ fontSize: 12.5, color: 'var(--sub)', marginTop: 4 }}>
            <a href="mailto:support@zeno.example.com" style={{ color: 'var(--accTxt)', textDecoration: 'none' }}>support@zeno.example.com</a>
            {' '}· replies within a day
          </div>
        </div>
      </div>

      <div style={{ ...cardBase, marginTop: 14, padding: '18px 20px' }}>
        <div style={{ fontWeight: 700, fontSize: 14, color: 'var(--txt)' }}>About me — who runs Zeno</div>
        <p style={{ margin: '10px 0 0', fontSize: 13, lineHeight: 1.65, color: 'var(--sub)' }}>
          Hi, I&apos;m <strong style={{ color: 'var(--txt)' }}>Niraj Patil</strong>, founder of Zeno. I built this because expense tracking shouldn&apos;t eat your weekends. If something looks wrong, it&apos;s usually a bug we can fix — not you. Reach me directly at{' '}
          <a href="mailto:support@zeno.example.com" style={{ color: 'var(--accTxt)', fontWeight: 600, textDecoration: 'none' }}>support@zeno.example.com</a>
          {' '}or{' '}
          <a href="mailto:support@zeno.example.com" style={{ color: 'var(--accTxt)', fontWeight: 600, textDecoration: 'none' }}>support@zeno.example.com</a>.
        </p>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginTop: 14 }}>
          <Link to="/about" style={{ fontSize: 12, fontWeight: 600, color: 'var(--accTxt)', textDecoration: 'none' }}>About Zeno →</Link>
          <Link to="/privacy" style={{ fontSize: 12, fontWeight: 600, color: 'var(--accTxt)', textDecoration: 'none' }}>Privacy Policy →</Link>
          <Link to="/terms" style={{ fontSize: 12, fontWeight: 600, color: 'var(--accTxt)', textDecoration: 'none' }}>Terms of Service →</Link>
          <Link to="/refunds" style={{ fontSize: 12, fontWeight: 600, color: 'var(--accTxt)', textDecoration: 'none' }}>Refund Policy →</Link>
        </div>
      </div>

      <div style={{ border: '1px solid var(--line)', borderRadius: 14, padding: '16px 20px', marginTop: 14, display: 'flex', alignItems: 'center', gap: 13 }}>
        <span style={{ width: 34, height: 34, borderRadius: 10, background: 'linear-gradient(145deg,#16B8A6,#0E8C80)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
          <svg width="17" height="17" viewBox="0 0 56 56" fill="none" stroke="#fff" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round"><path d="M17 21 H39" /><path d="M19 31 l6 6 l13 -14" /></svg>
        </span>
        <div style={{ flex: 1 }}>
          <div style={{ fontWeight: 700, fontSize: 13, color: 'var(--txt)' }}>About Zeno</div>
          <div style={{ fontSize: 12, color: 'var(--sub)', marginTop: 2 }}>The AI copilot for small and medium businesses.</div>
        </div>
        <span style={{ font: "500 10.5px 'JetBrains Mono',monospace", color: 'var(--mut)' }}>v2.0 · CONSOLE</span>
      </div>
    </ScreenWrap>
  );
}
