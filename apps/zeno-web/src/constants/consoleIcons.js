/* 24x24 stroke-icon path data from the Zeno Console design.
   Render inside an <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"
   stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">. */

export const ICONS = {
  dash: 'M4 4 h7 v7 h-7 z M13 4 h7 v4 h-7 z M13 11 h7 v9 h-7 z M4 14 h7 v6 h-7 z',
  exp: 'M6 3 h12 v18 l-3 -2 -3 2 -3 -2 -3 2 z M9 8 h6 M9 12 h6',
  ana: 'M4 20 h16 M7 16 v-5 M12 16 v-9 M17 16 v-3',
  bud: 'M12 3 a9 9 0 1 0 9 9 h-9 z M15 3.5 a9 9 0 0 1 5.5 5.5 h-5.5 z',
  goal: 'M12 3 a9 9 0 1 0 9 9 M12 7 v5 l3 2',
  tax: 'M6 3 h12 v18 H6 z M9 8 h6 M9 12 h6 M9 16 h3',
  invoice: 'M5 3 h10 l4 4 v14 H5 z M15 3 v4 h4 M8 12 h8 M8 16 h5 M12 9 v1',
  books: 'M4 5 h6 a2 2 0 0 1 2 2 v12 a2 2 0 0 0 -2 -2 H4 z M20 5 h-6 a2 2 0 0 0 -2 2 v12 a2 2 0 0 1 2 -2 h6 z',
  bank: 'M3 9 l9 -6 9 6 M4 9 v10 M20 9 v10 M2 21 h20 M8 13 v4 M12 13 v4 M16 13 v4',
  ask: 'M12 2 c1 4 2 5 3 6 c-2 .5 -3 2 -3 6 c0 -4 -1 -5.5 -3 -6 c1 -1 2 -2 3 -6 z M19 14 c.5 2 1 2.5 1.7 3 c-1.2.3 -1.7 1 -1.7 3 c0 -2 -.5 -2.7 -1.7 -3 c.7 -.5 1.2 -1 1.7 -3 z',
  invite: 'M9 8 a3 3 0 1 0 0.1 0 z M3 20 c.8 -3.4 3 -5 6 -5 s5.2 1.6 6 5 M16 5 a3 3 0 1 1 -.1 6 M18 15 c2 .6 3 2.2 3.4 5',
  set: 'M12 9 a3 3 0 1 0 0 6 a3 3 0 0 0 0 -6 z M12 2 v3 M12 19 v3 M2 12 h3 M19 12 h3 M4.9 4.9 l2.1 2.1 M17 17 l2.1 2.1 M19.1 4.9 L17 7 M7 17 l-2.1 2.1',
  help: 'M12 3 a9 9 0 1 0 0 18 a9 9 0 0 0 0 -18 z M9.5 9 a2.5 2.5 0 1 1 3.8 2.1 c-.8 .5 -1.3 1 -1.3 1.9 M12 17 v.1',
  user: 'M12 4 a4 4 0 1 0 .1 0 z M4 21 c1 -4 4 -6 8 -6 s7 2 8 6',
  out: 'M9 21 H5 a2 2 0 0 1 -2 -2 V5 a2 2 0 0 1 2 -2 h4 M16 17 l5 -5 -5 -5 M21 12 H9',
  moon: 'M21 12.8 A9 9 0 1 1 11.2 3 A7 7 0 0 0 21 12.8 z',
  sun: 'M12 8 a4 4 0 1 0 0 8 a4 4 0 0 0 0 -8 z M12 1.5 v2.5 M12 20 v2.5 M1.5 12 h2.5 M20 12 h2.5 M4.6 4.6 l1.8 1.8 M17.6 17.6 l1.8 1.8 M19.4 4.6 L17.6 6.4 M6.4 17.6 l-1.8 1.8',
  search: 'M11 4 a7 7 0 1 0 0 14 a7 7 0 0 0 0 -14 z M20 20 l-3.5 -3.5',
  upload: 'M12 3v12M7 10l5 5 5-5M4 21h16',
  plus: 'M12 5v14M5 12h14',
  arrow: 'M5 12h14M13 6l6 6-6 6',
  chevDown: 'M6 9l6 6 6-6',
  chevUp: 'M6 15l6-6 6 6',
  sync: 'M21 12a9 9 0 1 1-2.6-6.3M21 3v6h-6',
  send: 'M22 2L11 13M22 2l-7 20-4-9-9-4z',
  link: 'M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7',
  price: 'M12 2v20M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6',
  mail: 'M4 7l8 6 8-6M4 7h16v10H4V7z',
};

/** Convenience: a JSX-free spec you can spread — pages build the <svg> themselves. */
export const iconSvgProps = {
  viewBox: '0 0 24 24',
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.8,
  strokeLinecap: 'round',
  strokeLinejoin: 'round',
};
