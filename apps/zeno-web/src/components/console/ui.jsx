/* Shared Zeno Console primitives — token-driven, theme-agnostic.
   Every screen composes these so cards, headers, labels, and icons stay
   pixel-identical across the console. */
import { iconSvgProps } from '../../constants/consoleIcons';
import { cardBase, displayH1 } from './styles';

export function Icon({ path, size = 16, stroke = 'currentColor', width }) {
  return (
    <svg width={size} height={size} {...iconSvgProps} stroke={stroke} strokeWidth={width || iconSvgProps.strokeWidth}>
      <path d={path} />
    </svg>
  );
}

export function ScreenWrap({ children, width = 1240 }) {
  return (
    <div className="zc-up" style={{ maxWidth: width, margin: '0 auto' }}>
      {children}
    </div>
  );
}

export function PageHeader({ title, subtitle, right }) {
  return (
    <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 14, flexWrap: 'wrap' }}>
      <div>
        <h1 style={displayH1}>{title}</h1>
        {subtitle && <p style={{ margin: '5px 0 0', fontSize: 14, color: 'var(--sub)' }}>{subtitle}</p>}
      </div>
      {right}
    </div>
  );
}

export function Card({ children, style, className }) {
  return (
    <div className={className} style={{ ...cardBase, padding: '18px 20px', ...style }}>
      {children}
    </div>
  );
}

export function CardTitle({ children }) {
  return <span style={{ fontWeight: 700, fontSize: 14.5, color: 'var(--txt)' }}>{children}</span>;
}

export function LinkBtn({ children, onClick }) {
  return (
    <button type="button" onClick={onClick} style={{ background: 'none', border: 'none', color: 'var(--accTxt)', fontFamily: 'inherit', fontWeight: 600, fontSize: 12, cursor: 'pointer', padding: 0 }}>
      {children}
    </button>
  );
}

export function PrimaryButton({ children, onClick, type = 'button', style }) {
  return (
    <button type={type} onClick={onClick} className="zc-lift" style={{ display: 'inline-flex', alignItems: 'center', gap: 7, background: 'linear-gradient(145deg,#16B8A6,#0E8C80)', color: '#fff', border: '1px solid rgba(255,255,255,.14)', borderRadius: 9, padding: '8px 14px', fontFamily: 'inherit', fontWeight: 700, fontSize: 12.5, cursor: 'pointer', boxShadow: '0 8px 18px -8px rgba(14,140,128,.7)', ...style }}>
      {children}
    </button>
  );
}

export function GhostButton({ children, onClick, type = 'button', style }) {
  return (
    <button type={type} onClick={onClick} className="zc-hoverbd" style={{ display: 'inline-flex', alignItems: 'center', gap: 7, background: 'var(--chip)', color: 'var(--txt)', border: '1px solid var(--chipbd)', borderRadius: 9, padding: '8px 13px', fontFamily: 'inherit', fontWeight: 600, fontSize: 12.5, cursor: 'pointer', ...style }}>
      {children}
    </button>
  );
}
