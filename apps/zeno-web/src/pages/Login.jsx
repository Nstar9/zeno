import { useEffect, useState } from 'react';
import { useNavigate, useLocation, useSearchParams } from 'react-router-dom';
import { authAPI } from '../services/api';
import { setSession } from '../utils/auth';
import { setCheckoutPlan, resolvePostAuthRedirect } from '../utils/checkoutPlan';
import SeoHead from '../components/SeoHead';

const BACKEND_URL = (import.meta.env.VITE_API_URL || 'http://localhost:5001').replace(/\/api$/, '');
const GOOGLE_AUTH_URL = `${BACKEND_URL}/api/auth/google`;
const MICROSOFT_AUTH_URL = `${BACKEND_URL}/api/auth/microsoft`;

function Login() {
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();

  const [mode, setMode] = useState(location.pathname === '/signup' ? 'signup' : 'signin');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [remember, setRemember] = useState(true);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const isSignin = mode === 'signin';
  const isSignup = mode === 'signup';

  useEffect(() => {
    if (searchParams.get('plan') === 'pro') setCheckoutPlan('pro');
  }, [searchParams]);

  // Asked for while the page is still loading, so clicking Google goes
  // straight to Google instead of waiting on our API to answer with a
  // redirect -- which, on a cold instance, is the slowest wait in the
  // product. It also warms the API for the callback that comes back.
  const [googleUrl, setGoogleUrl] = useState(null);
  useEffect(() => {
    let live = true;
    authAPI.googleUrl()
      .then(({ data }) => { if (live && data?.url) setGoogleUrl(data.url); })
      .catch(() => {});
    return () => { live = false; };
  }, []);

  const startOAuth = (url) => {
    if (searchParams.get('plan') === 'pro') setCheckoutPlan('pro');
    window.location.href = url;
  };

  const goSignup = (e) => {
    e.preventDefault();
    setMode('signup');
    setError('');
    navigate('/signup', { replace: true });
  };

  const goSignin = (e) => {
    e.preventDefault();
    setMode('signin');
    setError('');
    navigate('/login', { replace: true });
  };

  const onSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      let response;
      if (isSignin) {
        response = await authAPI.login(email, password);
      } else {
        response = await authAPI.signup(email, password, fullName);
      }
      setSession({
        accessToken: response.data.access_token,
        refreshToken: response.data.refresh_token,
        user: response.data.user,
      });
      await resolvePostAuthRedirect(navigate);
    } catch (err) {
      const msg =
        err.response?.data?.message ||
        err.response?.data?.error ||
        (err.request ? 'Unable to reach server. Check your connection.' : 'Something went wrong.');
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <SeoHead
        title={isSignup ? 'Sign up | Zeno' : 'Sign in | Zeno'}
        description="Sign in or create a free Zeno account."
        path={isSignup ? '/signup' : '/login'}
        noIndex
      />
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,400;12..96,700;12..96,800&family=Hanken+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600&display=swap');

        @keyframes zBlob {
          0%,100% { transform: translate(0,0) scale(1); }
          33% { transform: translate(18px,-14px) scale(1.04); }
          66% { transform: translate(-12px,10px) scale(.97); }
        }
        @keyframes zFloat {
          0%,100% { transform: translateY(0); }
          50% { transform: translateY(-10px); }
        }
        @keyframes zFloatB {
          0%,100% { transform: translateY(0); }
          50% { transform: translateY(-6px); }
        }
        @keyframes zScan {
          0% { top: 12px; opacity: 0; }
          10% { opacity: 1; }
          90% { opacity: 1; }
          100% { top: calc(100% - 42px); opacity: 0; }
        }
        @keyframes zBlink {
          0%,100% { opacity: 1; }
          50% { opacity: .35; }
        }
        @keyframes zSpin {
          to { transform: rotate(360deg); }
        }

        #zeno-login .zh-social-btn:hover {
          border-color: rgba(14,140,128,.5) !important;
          box-shadow: 0 8px 20px -10px rgba(7,33,31,.22) !important;
          transform: translateY(-1px);
        }
        #zeno-login .zh-submit-btn:hover:not(:disabled) {
          transform: translateY(-2px);
          box-shadow: 0 22px 42px -12px rgba(14,140,128,.75) !important;
        }
        #zeno-login .zh-input:focus {
          border-color: var(--accent) !important;
          box-shadow: 0 0 0 3px rgba(14,140,128,.14) !important;
          outline: none;
        }
        #zeno-login .zh-pw-toggle:hover { color: var(--accent) !important; }
        #zeno-login .zh-forgot:hover { text-decoration: underline; }
        #zeno-login .zh-mode-link:hover { text-decoration: underline; }
        #zeno-login .zh-logo-link:hover { opacity: .85; }

        @media (max-width: 800px) {
          #zeno-login { grid-template-columns: 1fr !important; }
          #zeno-login .zh-left-panel { display: none !important; }
        }
      `}</style>

      <div
        id="zeno-login"
        style={{
          '--accent': '#0E8C80',
          minHeight: '100vh',
          display: 'grid',
          gridTemplateColumns: '1.04fr .96fr',
          fontFamily: "'Hanken Grotesk',system-ui,-apple-system,sans-serif",
          color: '#46595B',
          background: '#FBFCFB',
        }}
      >
        {/* ── LEFT — brand panel ── */}
        <div
          className="zh-left-panel"
          style={{
            position: 'relative',
            overflow: 'hidden',
            background: 'linear-gradient(160deg,#0A2A26 0%,#07201E 55%,#061A18 100%)',
            color: '#C9DEDB',
            padding: '46px 52px',
            display: 'flex',
            flexDirection: 'column',
          }}
        >
          {/* grid overlay */}
          <div style={{ position: 'absolute', inset: 0, backgroundImage: 'linear-gradient(rgba(94,234,212,.05) 1px,transparent 1px),linear-gradient(90deg,rgba(94,234,212,.05) 1px,transparent 1px)', backgroundSize: '44px 44px', maskImage: 'radial-gradient(ellipse 90% 80% at 40% 30%,#000 30%,transparent 78%)', WebkitMaskImage: 'radial-gradient(ellipse 90% 80% at 40% 30%,#000 30%,transparent 78%)', pointerEvents: 'none' }} />
          {/* blobs */}
          <div style={{ position: 'absolute', top: '-130px', right: '-90px', width: '480px', height: '480px', borderRadius: '50%', background: 'radial-gradient(circle at 40% 40%,rgba(22,184,166,.26),transparent 68%)', filter: 'blur(16px)', animation: 'zBlob 16s ease-in-out infinite', pointerEvents: 'none' }} />
          <div style={{ position: 'absolute', bottom: '-160px', left: '-110px', width: '440px', height: '440px', borderRadius: '50%', background: 'radial-gradient(circle,rgba(14,140,128,.22),transparent 70%)', filter: 'blur(18px)', animation: 'zBlob 21s ease-in-out infinite reverse', pointerEvents: 'none' }} />

          {/* brand */}
          <a href="/" className="zh-logo-link" style={{ display: 'flex', alignItems: 'center', gap: '11px', textDecoration: 'none', position: 'relative', flexShrink: 0 }}>
            <span style={{ width: '34px', height: '34px', borderRadius: '9px', background: 'linear-gradient(145deg,#16B8A6,#0E8C80)', boxShadow: '0 8px 18px -6px rgba(14,140,128,.8)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <svg width="20" height="20" viewBox="0 0 56 56" fill="none" stroke="#fff" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M17 21 H39" /><path d="M19 31 l6 6 l13 -14" />
              </svg>
            </span>
            <span style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: '22px', color: '#F2F8F7', letterSpacing: '-.02em' }}>Zeno</span>
          </a>

          {/* headline */}
          <div style={{ position: 'relative', marginTop: '46px', flexShrink: 0 }}>
            <div style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', background: 'rgba(22,184,166,.12)', border: '1px solid rgba(22,184,166,.26)', color: '#5EEAD4', padding: '7px 13px', borderRadius: '999px', font: "600 11px/1 'JetBrains Mono',monospace", letterSpacing: '.12em', textTransform: 'uppercase' }}>
              <span style={{ width: '6px', height: '6px', borderRadius: '50%', background: '#5EEAD4', boxShadow: '0 0 0 3px rgba(94,234,212,.2)', animation: 'zBlink 1.6s ease-in-out infinite' }} />
              AI Expense Management
            </div>
            <h1 style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: 'clamp(34px,3.4vw,46px)', lineHeight: 1.05, letterSpacing: '-.025em', color: '#F2F8F7', margin: '20px 0 0', maxWidth: '440px' }}>
              Welcome back to clean, complete books.
            </h1>
            <p style={{ fontSize: '16.5px', lineHeight: 1.55, color: '#8FB0AC', maxWidth: '400px', margin: '16px 0 0' }}>
              Sign in to keep scanning receipts, catching missed spend, and letting Zeno quietly tidy up behind you.
            </p>
          </div>

          {/* live scan visual */}
          <div style={{ position: 'relative', marginTop: 'auto', paddingTop: '38px' }}>
            <div style={{ position: 'relative', maxWidth: '392px', animation: 'zFloat 7.5s ease-in-out infinite' }}>
              <div style={{ background: '#fff', borderRadius: '18px', boxShadow: '0 40px 80px -34px rgba(0,0,0,.6)', border: '1px solid rgba(12,30,32,.06)', overflow: 'hidden' }}>
                {/* browser bar */}
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '12px 15px', borderBottom: '1px solid rgba(12,30,32,.06)', background: '#FBFCFB' }}>
                  <span style={{ width: '10px', height: '10px', borderRadius: '50%', background: '#FF5F57' }} />
                  <span style={{ width: '10px', height: '10px', borderRadius: '50%', background: '#FEBC2E' }} />
                  <span style={{ width: '10px', height: '10px', borderRadius: '50%', background: '#28C840' }} />
                  <div style={{ marginLeft: '6px', flex: 1, background: '#fff', border: '1px solid rgba(12,30,32,.08)', borderRadius: '7px', padding: '5px 11px', font: "500 11px 'JetBrains Mono',monospace", color: '#748587', display: 'flex', gap: '7px', alignItems: 'center' }}>
                    <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="5" y="11" width="14" height="9" rx="2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></svg>
                    zeno.example.com/scan
                  </div>
                </div>
                {/* receipt scan */}
                <div style={{ padding: '17px', display: 'grid', gridTemplateColumns: '.82fr 1fr', gap: '15px', alignItems: 'stretch' }}>
                  <div style={{ position: 'relative', background: '#F4F7F6', border: '1px solid rgba(12,30,32,.06)', borderRadius: '12px', padding: '14px', overflow: 'hidden' }}>
                    <div style={{ position: 'absolute', top: '9px', left: '11px', zIndex: 3, font: "600 9px 'JetBrains Mono',monospace", letterSpacing: '.1em', color: 'var(--accent)', textTransform: 'uppercase', animation: 'zBlink 1.4s ease-in-out infinite' }}>Scanning…</div>
                    <div style={{ position: 'relative', background: '#fff', borderRadius: '8px', boxShadow: '0 8px 18px -10px rgba(12,30,32,.22)', padding: '13px 12px', marginTop: '12px' }}>
                      <div style={{ textAlign: 'center', font: "600 10px 'JetBrains Mono',monospace", letterSpacing: '.08em', color: '#0C1E20' }}>HIGHLINE HOTEL</div>
                      <div style={{ height: '1px', background: 'repeating-linear-gradient(90deg,#D8E0E0 0 5px,transparent 5px 9px)', margin: '9px 0' }} />
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '9px', margin: '7px 0' }}>
                        <span style={{ height: '6px', width: '46%', background: '#E7ECEC', borderRadius: '4px' }} />
                        <span style={{ height: '6px', width: '22%', background: '#E7ECEC', borderRadius: '4px' }} />
                      </div>
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '9px', margin: '7px 0' }}>
                        <span style={{ height: '6px', width: '58%', background: '#E7ECEC', borderRadius: '4px' }} />
                        <span style={{ height: '6px', width: '18%', background: '#E7ECEC', borderRadius: '4px' }} />
                      </div>
                      <div style={{ height: '1px', background: '#EAEFEF', margin: '9px 0' }} />
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <span style={{ font: "600 10px 'JetBrains Mono',monospace", color: '#748587' }}>TOTAL</span>
                        <span style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: '15px', color: '#0C1E20' }}>$482.60</span>
                      </div>
                    </div>
                    <div style={{ position: 'absolute', left: '11px', right: '11px', height: '30px', top: '16px', borderRadius: '7px', background: 'linear-gradient(180deg,rgba(22,184,166,0),rgba(22,184,166,.22),rgba(22,184,166,0))', borderTop: '2px solid var(--accent)', borderBottom: '2px solid var(--accent)', boxShadow: '0 0 24px rgba(22,184,166,.5)', animation: 'zScan 2.8s cubic-bezier(.4,0,.2,1) infinite' }} />
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                      <span style={{ font: "600 9px 'JetBrains Mono',monospace", letterSpacing: '.12em', color: 'var(--accent)', textTransform: 'uppercase' }}>Extracted</span>
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', background: '#E7F6EE', color: '#1F9D6B', font: "600 10px 'JetBrains Mono',monospace", padding: '3px 8px', borderRadius: '999px' }}>
                        <span style={{ width: '5px', height: '5px', borderRadius: '50%', background: '#1F9D6B' }} />95%
                      </span>
                    </div>
                    <div style={{ background: '#F4F7F6', border: '1px solid rgba(12,30,32,.05)', borderRadius: '9px', padding: '8px 10px' }}>
                      <div style={{ font: "600 8px 'JetBrains Mono',monospace", letterSpacing: '.1em', color: '#9AA9AB', textTransform: 'uppercase' }}>Vendor</div>
                      <div style={{ fontWeight: 600, fontSize: '13px', color: '#0C1E20', marginTop: '2px' }}>Highline Hotel</div>
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px' }}>
                      <div style={{ background: '#F4F7F6', border: '1px solid rgba(12,30,32,.05)', borderRadius: '9px', padding: '8px 10px' }}>
                        <div style={{ font: "600 8px 'JetBrains Mono',monospace", letterSpacing: '.1em', color: '#9AA9AB', textTransform: 'uppercase' }}>Amount</div>
                        <div style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: '13px', color: '#0C1E20', marginTop: '2px' }}>$482.60</div>
                      </div>
                      <div style={{ background: '#F4F7F6', border: '1px solid rgba(12,30,32,.05)', borderRadius: '9px', padding: '8px 10px' }}>
                        <div style={{ font: "600 8px 'JetBrains Mono',monospace", letterSpacing: '.1em', color: '#9AA9AB', textTransform: 'uppercase' }}>Date</div>
                        <div style={{ fontWeight: 600, fontSize: '12px', color: '#0C1E20', marginTop: '2px' }}>May 18</div>
                      </div>
                    </div>
                    <div style={{ marginTop: '2px', display: 'inline-flex', alignItems: 'center', gap: '6px', background: 'var(--accent)', color: '#fff', fontWeight: 600, fontSize: '12px', padding: '8px 11px', borderRadius: '9px', alignSelf: 'flex-start' }}>
                      <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5" /></svg>
                      Saved to expenses
                    </div>
                  </div>
                </div>
              </div>
              {/* badge */}
              <div style={{ position: 'absolute', top: '-18px', right: '14px', background: '#0B2230', border: '1px solid rgba(94,234,212,.28)', borderRadius: '11px', padding: '8px 12px', boxShadow: '0 18px 34px -16px rgba(0,0,0,.7)', display: 'flex', alignItems: 'center', gap: '7px', animation: 'zFloatB 6s ease-in-out infinite' }}>
                <span style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: '14px', color: '#5EEAD4' }}>10h</span>
                <span style={{ fontWeight: 500, fontSize: '12px', color: '#8FA8B0' }}>saved / month</span>
              </div>
            </div>
          </div>

          {/* trust badges */}
          <div style={{ position: 'relative', marginTop: '34px', display: 'flex', alignItems: 'center', gap: '18px', flexWrap: 'wrap', color: '#6F908B', fontSize: '13px', flexShrink: 0 }}>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: '7px' }}>
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#5EEAD4" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><path d="M12 3l7 3v5c0 4.4-3 8.3-7 9.6C8 19.3 5 15.4 5 11V6z" /><path d="M9.5 12l1.8 1.8L15 10" /></svg>
              Bank-grade encryption
            </span>
            {/* This said "SOC 2 Type II". We are not SOC 2 certified -- the
                decision is to pursue it when a customer's deal depends on it.
                Claiming a certification we do not hold is
                the fastest way to lose the trust the badge is meant to build,
                and it is the kind of claim a buyer's security team verifies.
                Replaced with something true. */}
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: '7px' }}>
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#5EEAD4" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="9" /><path d="M8 12l2.5 2.5L16 9" /></svg>
              Your data, exportable and deletable anytime
            </span>
          </div>
        </div>

        {/* ── RIGHT — form ── */}
        <div style={{ position: 'relative', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '48px 40px', background: '#FBFCFB', overflow: 'hidden' }}>
          <div style={{ position: 'absolute', top: '-90px', right: '-70px', width: '320px', height: '320px', borderRadius: '50%', background: 'radial-gradient(circle at 40% 40%,rgba(22,184,166,.1),transparent 70%)', filter: 'blur(14px)', pointerEvents: 'none' }} />

          {/* top-right mode toggle */}
          <div style={{ position: 'absolute', top: '34px', right: '40px', fontSize: '14px', color: '#748587' }}>
            {isSignin && (
              <span>New here?{' '}
                <a href="/signup" onClick={goSignup} className="zh-mode-link" style={{ color: 'var(--accent)', fontWeight: 600, textDecoration: 'none' }}>Create an account</a>
              </span>
            )}
            {isSignup && (
              <span>Already have one?{' '}
                <a href="/login" onClick={goSignin} className="zh-mode-link" style={{ color: 'var(--accent)', fontWeight: 600, textDecoration: 'none' }}>Sign in</a>
              </span>
            )}
          </div>

          <div style={{ position: 'relative', width: '100%', maxWidth: '404px' }}>
            {/* header */}
            {isSignin && (
              <div>
                <h2 style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: '34px', lineHeight: 1.06, letterSpacing: '-.02em', color: '#0C1E20', margin: 0 }}>Sign in</h2>
                <p style={{ fontSize: '16px', color: '#5A6C6E', margin: '9px 0 0' }}>Welcome back — let's get to your expenses.</p>
              </div>
            )}
            {isSignup && (
              <div>
                <h2 style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: '34px', lineHeight: 1.06, letterSpacing: '-.02em', color: '#0C1E20', margin: 0 }}>Create your account</h2>
                <p style={{ fontSize: '16px', color: '#5A6C6E', margin: '9px 0 0' }}>Start free — unlimited receipt scanning, no card required.</p>
              </div>
            )}

            {/* error */}
            {error && (
              <div style={{ marginTop: '18px', padding: '12px 14px', background: '#FEF2F2', border: '1px solid #FECACA', borderRadius: '10px', fontSize: '14px', color: '#B91C1C' }}>
                {error}
              </div>
            )}

            {/* social SSO buttons */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '11px', marginTop: '30px' }}>
              <button
                type="button"
                className="zh-social-btn"
                onClick={() => startOAuth(googleUrl || GOOGLE_AUTH_URL)}
                style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '11px', width: '100%', background: '#fff', border: '1px solid rgba(12,30,32,.14)', borderRadius: '13px', padding: '13px 16px', fontFamily: 'inherit', fontWeight: 600, fontSize: '15px', color: '#0C1E20', cursor: 'pointer', boxShadow: '0 1px 2px rgba(12,30,32,.04)', transition: 'border-color .18s,box-shadow .18s,transform .18s' }}
              >
                <svg width="19" height="19" viewBox="0 0 24 24">
                  <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
                  <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
                  <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93z" />
                  <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
                </svg>
                <span>Continue with Google</span>
              </button>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '11px' }}>
                <button
                  type="button"
                  className="zh-social-btn"
                  onClick={() => setError('Apple sign-in coming soon.')}
                  style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '9px', background: '#fff', border: '1px solid rgba(12,30,32,.14)', borderRadius: '13px', padding: '13px 14px', fontFamily: 'inherit', fontWeight: 600, fontSize: '14.5px', color: '#0C1E20', cursor: 'pointer', boxShadow: '0 1px 2px rgba(12,30,32,.04)', transition: 'border-color .18s,box-shadow .18s,transform .18s' }}
                >
                  <svg width="17" height="17" viewBox="0 0 24 24" fill="#0C1E20"><path d="M17.05 12.04c-.03-2.7 2.2-3.99 2.3-4.06-1.25-1.84-3.2-2.09-3.9-2.12-1.66-.17-3.24.97-4.08.97-.84 0-2.14-.95-3.52-.92-1.81.03-3.48 1.05-4.41 2.67-1.88 3.27-.48 8.11 1.35 10.76.9 1.3 1.96 2.75 3.35 2.7 1.34-.05 1.85-.87 3.47-.87 1.62 0 2.08.87 3.5.84 1.45-.03 2.36-1.32 3.24-2.62 1.02-1.5 1.44-2.96 1.46-3.04-.03-.01-2.8-1.07-2.83-4.25zM14.46 4.16c.74-.9 1.24-2.15 1.1-3.39-1.07.04-2.36.71-3.12 1.61-.68.8-1.28 2.07-1.12 3.29 1.19.09 2.4-.61 3.14-1.51z" /></svg>
                  <span>Apple</span>
                </button>
                <button
                  type="button"
                  className="zh-social-btn"
                  onClick={() => startOAuth(MICROSOFT_AUTH_URL)}
                  style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '9px', background: '#fff', border: '1px solid rgba(12,30,32,.14)', borderRadius: '13px', padding: '13px 14px', fontFamily: 'inherit', fontWeight: 600, fontSize: '14.5px', color: '#0C1E20', cursor: 'pointer', boxShadow: '0 1px 2px rgba(12,30,32,.04)', transition: 'border-color .18s,box-shadow .18s,transform .18s' }}
                >
                  <svg width="16" height="16" viewBox="0 0 24 24">
                    <rect x="1" y="1" width="10" height="10" fill="#F25022" />
                    <rect x="13" y="1" width="10" height="10" fill="#7FBA00" />
                    <rect x="1" y="13" width="10" height="10" fill="#00A4EF" />
                    <rect x="13" y="13" width="10" height="10" fill="#FFB900" />
                  </svg>
                  <span>Microsoft</span>
                </button>
              </div>
            </div>

            {/* divider */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '14px', margin: '24px 0' }}>
              <span style={{ flex: 1, height: '1px', background: 'rgba(12,30,32,.1)' }} />
              <span style={{ font: "600 11px 'JetBrains Mono',monospace", letterSpacing: '.1em', textTransform: 'uppercase', color: '#9AA9AB' }}>or with email</span>
              <span style={{ flex: 1, height: '1px', background: 'rgba(12,30,32,.1)' }} />
            </div>

            {/* form */}
            <form onSubmit={onSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              {/* full name (signup only) */}
              {isSignup && (
                <label style={{ display: 'block' }}>
                  <span style={{ display: 'block', fontWeight: 600, fontSize: '13.5px', color: '#2C3E40', marginBottom: '7px' }}>Full name</span>
                  <span style={{ position: 'relative', display: 'block' }}>
                    <span style={{ position: 'absolute', left: '14px', top: '50%', transform: 'translateY(-50%)', color: '#9AA9AB', display: 'flex' }}>
                      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="8" r="3.6" /><path d="M5 20c.8-3.4 3.6-5 7-5s6.2 1.6 7 5" /></svg>
                    </span>
                    <input
                      type="text"
                      placeholder="Maya Rivera"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      className="zh-input"
                      style={{ width: '100%', background: '#fff', border: '1px solid rgba(12,30,32,.14)', borderRadius: '12px', padding: '13px 14px 13px 44px', fontFamily: 'inherit', fontSize: '15px', color: '#0C1E20', outline: 'none', transition: 'border-color .18s,box-shadow .18s', boxSizing: 'border-box' }}
                    />
                  </span>
                </label>
              )}

              {/* email */}
              <label style={{ display: 'block' }}>
                <span style={{ display: 'block', fontWeight: 600, fontSize: '13.5px', color: '#2C3E40', marginBottom: '7px' }}>Email address</span>
                <span style={{ position: 'relative', display: 'block' }}>
                  <span style={{ position: 'absolute', left: '14px', top: '50%', transform: 'translateY(-50%)', color: '#9AA9AB', display: 'flex' }}>
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="5" width="18" height="14" rx="2.5" /><path d="M4 7l8 6 8-6" /></svg>
                  </span>
                  <input
                    type="email"
                    placeholder="you@company.com"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="zh-input"
                    style={{ width: '100%', background: '#fff', border: '1px solid rgba(12,30,32,.14)', borderRadius: '12px', padding: '13px 14px 13px 44px', fontFamily: 'inherit', fontSize: '15px', color: '#0C1E20', outline: 'none', transition: 'border-color .18s,box-shadow .18s', boxSizing: 'border-box' }}
                  />
                </span>
              </label>

              {/* password */}
              <label style={{ display: 'block' }}>
                <span style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '7px' }}>
                  <span style={{ fontWeight: 600, fontSize: '13.5px', color: '#2C3E40' }}>Password</span>
                  {isSignin && (
                    <a href="#" className="zh-forgot" style={{ fontSize: '13px', fontWeight: 600, color: 'var(--accent)', textDecoration: 'none' }}>Forgot password?</a>
                  )}
                </span>
                <span style={{ position: 'relative', display: 'block' }}>
                  <span style={{ position: 'absolute', left: '14px', top: '50%', transform: 'translateY(-50%)', color: '#9AA9AB', display: 'flex' }}>
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><rect x="5" y="11" width="14" height="9" rx="2.2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></svg>
                  </span>
                  <input
                    type={showPw ? 'text' : 'password'}
                    placeholder="Enter your password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="zh-input"
                    style={{ width: '100%', background: '#fff', border: '1px solid rgba(12,30,32,.14)', borderRadius: '12px', padding: '13px 44px 13px 44px', fontFamily: 'inherit', fontSize: '15px', color: '#0C1E20', outline: 'none', transition: 'border-color .18s,box-shadow .18s', boxSizing: 'border-box' }}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPw((v) => !v)}
                    className="zh-pw-toggle"
                    aria-label="Toggle password visibility"
                    style={{ position: 'absolute', right: '6px', top: '50%', transform: 'translateY(-50%)', background: 'none', border: 'none', cursor: 'pointer', color: '#9AA9AB', padding: '8px', display: 'flex', borderRadius: '8px', transition: 'color .15s' }}
                  >
                    {showPw ? (
                      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><path d="M3 3l18 18" /><path d="M10.6 10.6a2 2 0 0 0 2.8 2.8" /><path d="M9.4 5.2A9.5 9.5 0 0 1 12 5c5 0 9 5 9 7a13 13 0 0 1-2.2 2.9M6.1 6.1C3.8 7.5 2 10.3 2 12c0 1.4 2.6 5.4 7 6.6" /></svg>
                    ) : (
                      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7-10-7-10-7z" /><circle cx="12" cy="12" r="3" /></svg>
                    )}
                  </button>
                </span>
              </label>

              {/* remember me (signin only) */}
              {isSignin && (
                <label style={{ display: 'flex', alignItems: 'center', gap: '10px', cursor: 'pointer', userSelect: 'none', marginTop: '-2px' }}>
                  <input
                    type="checkbox"
                    checked={remember}
                    onChange={() => setRemember((v) => !v)}
                    style={{ position: 'absolute', opacity: 0, width: 0, height: 0 }}
                  />
                  <span style={{ width: '20px', height: '20px', borderRadius: '6px', border: `1.5px solid ${remember ? 'var(--accent)' : 'rgba(12,30,32,.2)'}`, display: 'inline-flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0, background: remember ? 'var(--accent)' : 'transparent', transition: 'all .15s' }}>
                    {remember && (
                      <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5" /></svg>
                    )}
                  </span>
                  <span style={{ fontSize: '14px', color: '#46595B' }}>Keep me signed in</span>
                </label>
              )}

              {/* submit */}
              <button
                type="submit"
                disabled={loading}
                className="zh-submit-btn"
                style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '9px', width: '100%', background: 'linear-gradient(145deg,#16B8A6,#0E8C80)', color: '#fff', border: '1px solid rgba(255,255,255,.16)', borderRadius: '13px', padding: '15px', fontFamily: 'inherit', fontWeight: 700, fontSize: '16px', cursor: loading ? 'not-allowed' : 'pointer', boxShadow: '0 16px 32px -12px rgba(14,140,128,.65)', transition: 'transform .18s,box-shadow .18s', marginTop: '2px', opacity: loading ? 0.75 : 1 }}
              >
                {loading ? (
                  <>
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" style={{ animation: 'zSpin .8s linear infinite' }}><path d="M12 2a10 10 0 0 1 10 10" /></svg>
                    {isSignin ? 'Signing in…' : 'Creating account…'}
                  </>
                ) : (
                  <>
                    <span>{isSignin ? 'Sign in' : 'Create account'}</span>
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
                  </>
                )}
              </button>
            </form>

            <p style={{ fontSize: '12.5px', lineHeight: 1.5, color: '#9AA9AB', textAlign: 'center', margin: '22px 0 0' }}>
              By continuing you agree to Zeno's{' '}
              <a href="#" style={{ color: '#5A6C6E', fontWeight: 600, textDecoration: 'none' }}>Terms</a>
              {' '}and{' '}
              <a href="#" style={{ color: '#5A6C6E', fontWeight: 600, textDecoration: 'none' }}>Privacy Policy</a>.
            </p>
          </div>
        </div>
      </div>
    </>
  );
}

export default Login;
