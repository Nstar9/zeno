/* Category colors + chip/tag/confidence helpers for the Zeno Console.
   Ported from the design's Component class so every screen styles
   categories and confidence identically in both themes. */

export const CATEGORY_COLORS = {
  'Software & Subscriptions': '#A78BFA',
  'Professional Services': '#4ADE80',
  'Other': '#7E979E',
  'Meals & Entertainment': '#F0A861',
  'Office Supplies': '#F27FA5',
  'Travel': '#6AA6F8',
};

const CATEGORY_TAGS = {
  'Software & Subscriptions': 'SW',
  'Professional Services': 'PS',
  'Other': 'OT',
  'Meals & Entertainment': 'ME',
  'Office Supplies': 'OF',
  'Travel': 'TR',
};

// Darkened category text for the light theme (design's catFg map)
const CATEGORY_FG_LIGHT = {
  '#4ADE80': '#1E9A50',
  '#F0A861': '#B4712B',
  '#A78BFA': '#7C5CE0',
  '#F27FA5': '#C94E78',
  '#6AA6F8': '#3573D9',
  '#7E979E': '#5B7470',
};

export const categoryColor = (cat) => CATEGORY_COLORS[cat] || '#7E979E';
export const categoryTag = (cat) => CATEGORY_TAGS[cat] || 'OT';

// chip background / border alpha (dark uses lighter tint than light)
export const catTint = (hex, isDark) => hex + (isDark ? '14' : '1C');
export const catLine = (hex) => hex + '3D';
export const catFg = (hex, isDark) => (isDark ? hex : CATEGORY_FG_LIGHT[hex] || hex);

/** Everything a category cell/chip needs, in one call. */
export function categoryStyle(cat, isDark) {
  const color = categoryColor(cat);
  return {
    color: catFg(color, isDark),
    tint: catTint(color, isDark),
    line: catLine(color),
    tag: categoryTag(cat),
  };
}

/** Confidence dot/text color: >=90 green, >=70 amber, else red; null = muted. */
export function confidenceColor(conf, isDark) {
  if (conf === null || conf === undefined || conf === '') return 'var(--mut)';
  const n = typeof conf === 'number' ? conf : parseInt(conf, 10);
  if (Number.isNaN(n)) return 'var(--mut)';
  if (n >= 90) return isDark ? '#4ADE80' : '#1E9A50';
  if (n >= 70) return isDark ? '#F0A861' : '#B4712B';
  return '#F2616B';
}
