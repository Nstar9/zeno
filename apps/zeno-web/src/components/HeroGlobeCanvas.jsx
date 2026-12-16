import { useEffect, useRef } from 'react';

const ACCENT = '#0E8C80';

function hexToRgb(hex) {
  let h = (hex || ACCENT).replace('#', '');
  if (h.length === 3) h = h.split('').map((c) => c + c).join('');
  const n = parseInt(h, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function project(p, cx, cy, scale, cosx, sinx, cosy, siny) {
  const x1 = p.x * cosy - p.z * siny;
  const z1 = p.x * siny + p.z * cosy;
  const y2 = p.y * cosx - z1 * sinx;
  const z2 = p.y * sinx + z1 * cosx;
  const persp = 1 / (2.2 - z2 * 0.55);
  return {
    sx: cx + x1 * scale * persp,
    sy: cy + y2 * scale * persp,
    d: Math.max(0, Math.min(1, (z2 + 1) / 2)),
    persp,
  };
}

function buildShell() {
  const N = 260;
  const shell = [];
  for (let i = 0; i < N; i++) {
    const y = 1 - (i / (N - 1)) * 2;
    const r = Math.sqrt(Math.max(0, 1 - y * y));
    const t = Math.PI * (3 - Math.sqrt(5)) * i;
    shell.push({ x: Math.cos(t) * r * 1.35, y: y * 1.35, z: Math.sin(t) * r * 1.35 });
  }
  for (const p of shell) {
    p.nb = shell
      .map((q) => ({ q, d: (q.x - p.x) ** 2 + (q.y - p.y) ** 2 + (q.z - p.z) ** 2 }))
      .sort((a, b) => a.d - b.d)
      .slice(1, 3)
      .map((o) => o.q);
  }
  return shell;
}

function buildIcosahedron() {
  const g = (1 + Math.sqrt(5)) / 2;
  let ico = [
    [-1, g, 0], [1, g, 0], [-1, -g, 0], [1, -g, 0], [0, -1, g], [0, 1, g],
    [0, -1, -g], [0, 1, -g], [g, 0, -1], [g, 0, 1], [-g, 0, -1], [-g, 0, 1],
  ];
  const L = Math.hypot(1, g);
  ico = ico.map((v) => ({ x: v[0] / L * 0.8, y: v[1] / L * 0.8, z: v[2] / L * 0.8 }));
  const edges = [];
  for (let i = 0; i < ico.length; i++) {
    for (let j = i + 1; j < ico.length; j++) {
      const d = (ico[i].x - ico[j].x) ** 2 + (ico[i].y - ico[j].y) ** 2 + (ico[i].z - ico[j].z) ** 2;
      if (d < 1.3) edges.push([i, j]);
    }
  }
  return { ico, edges };
}

const SHELL = buildShell();
const { ico: ICO, edges: ICO_EDGES } = buildIcosahedron();

export default function HeroGlobeCanvas({ accentColor = ACCENT, intensity = 0.6, className = '' }) {
  const canvasRef = useRef(null);
  const stateRef = useRef({
    mouse: { x: 0, y: 0, tx: 0, ty: 0 },
    rot: { x: -0.2, tx: -0.2 },
    yaw: 0,
    scrollY: 0,
    ringA: 0,
    visible: true,
  });

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const narrow = window.matchMedia('(max-width: 860px)').matches;
    if (reduce) return;

    const ctx = canvas.getContext('2d');
    const dpr = Math.min(window.devicePixelRatio || 1, narrow ? 1.5 : 2);
    let W = 0;
    let H = 0;

    const resize = () => {
      W = canvas.clientWidth;
      H = canvas.clientHeight;
      canvas.width = W * dpr;
      canvas.height = H * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    window.addEventListener('resize', resize);

    const st = stateRef.current;
    const onMove = (e) => {
      st.mouse.tx = e.clientX / window.innerWidth - 0.5;
      st.mouse.ty = e.clientY / window.innerHeight - 0.5;
    };
    const onScroll = () => {
      st.scrollY = window.scrollY || window.pageYOffset || 0;
    };
    window.addEventListener('mousemove', onMove, { passive: true });
    window.addEventListener('scroll', onScroll, { passive: true });

    const io = new IntersectionObserver(
      ([entry]) => { st.visible = entry.isIntersecting; },
      { threshold: 0.05 },
    );
    io.observe(canvas);

    const [cr, cg, cb] = hexToRgb(accentColor);
    const rgba = (a) => `rgba(${cr},${cg},${cb},${a})`;

    let raf = 0;
    const draw = () => {
      raf = requestAnimationFrame(draw);
      if (!st.visible || W === 0 || H === 0) return;

      const bgIntensity = narrow ? intensity * 0.55 : intensity;

      st.mouse.x += (st.mouse.tx - st.mouse.x) * 0.05;
      st.mouse.y += (st.mouse.ty - st.mouse.y) * 0.05;
      st.rot.tx = -0.2 + st.mouse.y * 0.6 * bgIntensity - st.scrollY * 0.0006;
      st.rot.x += (st.rot.tx - st.rot.x) * 0.04;
      st.yaw += 0.0016 + st.mouse.x * 0.006 * bgIntensity;
      st.ringA += 0.01;

      ctx.clearRect(0, 0, W, H);
      const cx = W * 0.62;
      const cy = H * 0.44;
      const scale = Math.min(W, H) * (narrow ? 0.42 : 0.5);
      const cosx = Math.cos(st.rot.x);
      const sinx = Math.sin(st.rot.x);
      const cosy = Math.cos(st.yaw);
      const siny = Math.sin(st.yaw);

      const rg = ctx.createRadialGradient(cx, cy, 0, cx, cy, scale * 1.6);
      rg.addColorStop(0, rgba(0.14));
      rg.addColorStop(0.5, rgba(0.05));
      rg.addColorStop(1, rgba(0));
      ctx.fillStyle = rg;
      ctx.fillRect(0, 0, W, H);

      for (const p of SHELL) {
        p._ = project(p, cx, cy, scale, cosx, sinx, cosy, siny);
      }
      ctx.lineWidth = 1;
      for (const p of SHELL) {
        for (const q of p.nb) {
          ctx.strokeStyle = rgba((Math.min(p._.d, q._.d) * 0.22).toFixed(3));
          ctx.beginPath();
          ctx.moveTo(p._.sx, p._.sy);
          ctx.lineTo(q._.sx, q._.sy);
          ctx.stroke();
        }
      }
      for (const p of SHELL) {
        ctx.fillStyle = rgba((0.2 + p._.d * 0.5).toFixed(3));
        ctx.beginPath();
        ctx.arc(p._.sx, p._.sy, 0.8 + p._.d * 1.8, 0, Math.PI * 2);
        ctx.fill();
      }

      const RS = 60;
      for (let i = 0; i < RS; i++) {
        const a = st.ringA + (i / RS) * Math.PI * 2;
        const rp = project(
          { x: Math.cos(a) * 1.7, y: Math.sin(a) * 0.25, z: Math.sin(a) * 1.7 },
          cx, cy, scale, cosx, sinx, cosy, siny,
        );
        ctx.fillStyle = rgba((0.15 + rp.d * 0.55).toFixed(3));
        ctx.beginPath();
        ctx.arc(rp.sx, rp.sy, 0.6 + rp.d * 1.6, 0, Math.PI * 2);
        ctx.fill();
      }

      const proj = ICO.map((v) => project(v, cx, cy, scale, cosx, sinx, cosy, siny));
      ctx.lineWidth = 1.4;
      for (const [i, j] of ICO_EDGES) {
        const d = (proj[i].d + proj[j].d) / 2;
        ctx.strokeStyle = rgba((0.15 + d * 0.6).toFixed(3));
        ctx.beginPath();
        ctx.moveTo(proj[i].sx, proj[i].sy);
        ctx.lineTo(proj[j].sx, proj[j].sy);
        ctx.stroke();
      }
      for (const p of proj) {
        ctx.fillStyle = rgba((0.4 + p.d * 0.55).toFixed(3));
        ctx.beginPath();
        ctx.arc(p.sx, p.sy, 1.4 + p.d * 2.4, 0, Math.PI * 2);
        ctx.fill();
      }

      const cgrad = ctx.createRadialGradient(cx, cy, 0, cx, cy, scale * 0.32);
      cgrad.addColorStop(0, rgba(0.5));
      cgrad.addColorStop(1, rgba(0));
      ctx.fillStyle = cgrad;
      ctx.beginPath();
      ctx.arc(cx, cy, scale * 0.32, 0, Math.PI * 2);
      ctx.fill();

      const RS2 = 74;
      for (let i = 0; i < RS2; i++) {
        const a = -st.ringA * 0.85 + (i / RS2) * Math.PI * 2;
        const rp = project(
          { x: Math.cos(a) * 1.95, y: Math.sin(a) * 1.45, z: Math.sin(a) * 0.4 },
          cx, cy, scale, cosx, sinx, cosy, siny,
        );
        ctx.fillStyle = rgba((0.1 + rp.d * 0.5).toFixed(3));
        ctx.beginPath();
        ctx.arc(rp.sx, rp.sy, 0.5 + rp.d * 1.5, 0, Math.PI * 2);
        ctx.fill();
      }

      for (let k = 0; k < 10; k++) {
        const a = st.ringA * 0.3 + k * 0.63;
        const rad = 2.4 + Math.sin(a * 1.3 + k) * 0.5;
        const mp = project(
          { x: Math.cos(a) * rad, y: Math.cos(a * 0.7 + k) * 1.8, z: Math.sin(a) * rad },
          cx, cy, scale, cosx, sinx, cosy, siny,
        );
        ctx.fillStyle = rgba((0.08 + mp.d * 0.45).toFixed(3));
        ctx.beginPath();
        ctx.arc(mp.sx, mp.sy, 0.6 + mp.d * 2, 0, Math.PI * 2);
        ctx.fill();
      }
    };

    raf = requestAnimationFrame(draw);

    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener('resize', resize);
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('scroll', onScroll);
      io.disconnect();
    };
  }, [accentColor, intensity]);

  return (
    <canvas
      ref={canvasRef}
      className={className}
      aria-hidden
      style={{
        position: 'absolute',
        inset: 0,
        width: '100%',
        height: '100%',
        zIndex: 0,
        display: 'block',
        pointerEvents: 'none',
      }}
    />
  );
}
