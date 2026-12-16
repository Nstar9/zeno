import { useEffect, useRef, useState } from 'react';
import toast from 'react-hot-toast';

import { chatAPI } from '../services/api';
import { Icon } from '../components/console/ui';
import { cardBase, displayH1 } from '../components/console/styles';
import { ICONS } from '../constants/consoleIcons';

const SUGGESTIONS = [
  'How much can I deduct this year?',
  'How much can I spend on vacation?',
  'When will I reach my vacation goal?',
  'How much should I set aside for quarterly taxes?',
  "What's my average monthly burn?",
  'Which charges are missing receipts?',
  'What subscriptions am I paying for?',
];

export default function Ask() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [thinking, setThinking] = useState(false);
  const bottomRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages, thinking]);

  const send = async (text) => {
    const message = (text || input).trim();
    if (!message || thinking) return;
    const history = messages.map(({ role, content }) => ({ role, content }));
    setMessages((prev) => [...prev, { role: 'user', content: message }]);
    setInput('');
    setThinking(true);
    try {
      const res = await chatAPI.send(message, history);
      setMessages((prev) => [...prev, { role: 'assistant', content: res.data.reply }]);
    } catch (error) {
      const status = error.response?.status;
      toast.error(status === 503 ? 'Ask Zeno is not set up on this server yet.' : (error.response?.data?.error || 'Something went wrong. Try again.'));
      setMessages((prev) => prev.slice(0, -1));
      setInput(message);
    } finally {
      setThinking(false);
      inputRef.current?.focus();
    }
  };

  return (
    <div className="zc-up" style={{ maxWidth: 760, margin: '0 auto', display: 'flex', flexDirection: 'column', minHeight: '100%' }}>
      <div style={{ textAlign: 'center', paddingTop: 8 }}>
        <h1 style={{ ...displayH1, display: 'inline-flex', alignItems: 'center', gap: 10 }}>
          <span style={{ width: 34, height: 34, borderRadius: 10, background: 'linear-gradient(145deg,#16B8A6,#0E8C80)', display: 'inline-flex', alignItems: 'center', justifyContent: 'center' }}>
            <Icon path={ICONS.ask} size={18} stroke="#fff" />
          </span>
          Ask Zeno
        </h1>
        <p style={{ margin: '6px 0 0', fontSize: 14, color: 'var(--sub)' }}>Expense, cash-flow, and tax answers from your real books — never guesses.</p>
      </div>

      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 14, marginTop: 26 }}>
        {messages.map((m, i) => (
          m.role === 'user' ? (
            <div key={i} style={{ alignSelf: 'flex-end', background: 'linear-gradient(145deg,#16B8A6,#0E8C80)', color: '#fff', fontWeight: 600, fontSize: 13.5, padding: '11px 16px', borderRadius: '14px 14px 4px 14px', maxWidth: '75%', whiteSpace: 'pre-wrap' }}>{m.content}</div>
          ) : (
            <div key={i} style={{ alignSelf: 'flex-start', ...cardBase, padding: '14px 16px', maxWidth: '88%' }}>
              <div style={{ fontSize: 13.5, lineHeight: 1.6, color: 'var(--b2)', whiteSpace: 'pre-wrap' }}>{m.content}</div>
            </div>
          )
        ))}

        {thinking && (
          <div style={{ alignSelf: 'flex-start', ...cardBase, padding: '14px 16px', display: 'inline-flex', gap: 5 }}>
            {[0, 1, 2].map((d) => <span key={d} style={{ width: 7, height: 7, borderRadius: '50%', background: 'var(--acc)', animation: `zBlink 1.2s ease-in-out ${d * 0.15}s infinite` }} />)}
          </div>
        )}

        {messages.length === 0 && !thinking && (
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 6 }}>
            {SUGGESTIONS.map((s) => (
              <button key={s} type="button" onClick={() => send(s)} className="zc-hoverbd" style={{ fontWeight: 600, fontSize: 12, color: 'var(--b2)', background: 'var(--chip)', border: '1px solid var(--chipbd)', padding: '8px 13px', borderRadius: 9, cursor: 'pointer', fontFamily: 'inherit' }}>{s}</button>
            ))}
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <form onSubmit={(e) => { e.preventDefault(); send(); }} style={{ marginTop: 16, position: 'relative' }}>
        <input ref={inputRef} type="text" value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask about your money…" maxLength={2000} className="zc-focusbd" style={{ width: '100%', background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 13, padding: '15px 52px 15px 16px', fontFamily: 'inherit', fontSize: 14, color: 'var(--txt)', outline: 'none' }} />
        <button type="submit" disabled={!input.trim() || thinking} style={{ position: 'absolute', right: 7, top: '50%', transform: 'translateY(-50%)', width: 36, height: 36, borderRadius: 10, background: 'linear-gradient(145deg,#16B8A6,#0E8C80)', border: 'none', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', opacity: !input.trim() || thinking ? 0.5 : 1 }}>
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d={ICONS.send} /></svg>
        </button>
      </form>
      <div style={{ font: "500 10.5px 'JetBrains Mono',monospace", color: 'var(--mut)', textAlign: 'center', marginTop: 10 }}>Planning figures are estimates, not tax or financial advice.</div>
    </div>
  );
}
