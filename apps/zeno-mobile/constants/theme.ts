/** Zeno mobile design system.
 *
 * Dark, because a phone opened at a warehouse door or on the sofa at 11pm
 * is the phone this app is for. The palette is the web console's, turned
 * over: the same mint accent, the same three type families, read light on
 * deep green-black instead of dark on off-white.
 *
 * Two surface levels matter and are easy to get backwards. A `surface` card
 * sits *above* the screen and is lighter than it. A `surfaceSunken` tile
 * sits *inside* a card and is darker than it. Stat tiles, input wells and
 * anything inset use the sunken one; everything else uses the card.
 */

export const colors = {
  // Interactive fill. Text on it is `onAccent`, never white -- white on
  // mint is about 2.4:1 and unreadable.
  accent: '#16B8A6',
  onAccent: '#04110F',
  // The bright mint, for text, icons and eyebrows on a dark ground (~11:1).
  accentText: '#5EEAD4',
  accentLight: '#5EEAD4',
  accentDeep: '#0E8C80',
  accentSoft: 'rgba(22,184,166,0.10)',
  accentBorder: 'rgba(22,184,166,0.28)',
  accentGlow: 'rgba(94,234,212,0.45)',

  // Ground and surfaces.
  bgDeep: '#04110F',
  bg: '#061A18',
  surface: '#0C2320',
  surfaceSunken: 'rgba(0,0,0,0.25)',
  surfaceRaised: '#123230',
  bgDark: '#04110F',

  // Type.
  ink: '#F2F8F7',
  inkBody: '#B8D0CC',
  inkMuted: '#8FB0AC',
  inkSub: '#5F7F7B',

  line: 'rgba(255,255,255,0.07)',
  lineStrong: 'rgba(255,255,255,0.13)',

  danger: '#FF8891',
  dangerSoft: 'rgba(255,136,145,0.12)',
  success: '#4ADE80',
  warn: '#F0A861',

  white: '#FFFFFF',
  panelText: '#F2F8F7',
  panelMuted: '#8FB0AC',
  mint: '#5EEAD4',
};

/** Gradients, as the tuples expo-linear-gradient wants. */
export const gradients = {
  mark: ['#16B8A6', '#0E8C80'] as const,
  hero: ['#0A2A26', '#07201E', '#061A18'] as const,
  screen: ['#061A18', '#04110F'] as const,
};

export const fonts = {
  display: 'BricolageGrotesque_700Bold',
  displayExtra: 'BricolageGrotesque_800ExtraBold',
  body: 'HankenGrotesk_400Regular',
  bodyMedium: 'HankenGrotesk_500Medium',
  bodySemi: 'HankenGrotesk_600SemiBold',
  bodyBold: 'HankenGrotesk_700Bold',
  mono: 'JetBrainsMono_600SemiBold',
};

export const radii = {
  sm: 8,
  md: 12,
  lg: 16,
  xl: 18,
  xxl: 22,
  pill: 999,
};

export const spacing = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  x2: 24,
  x3: 32,
};

export const shadows = {
  // On a dark ground a drop shadow barely reads, so cards are separated by
  // their border and their lift in tone. The shadow is kept only for depth
  // on Android, where elevation does the work.
  card: {
    shadowColor: '#000000',
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.3,
    shadowRadius: 20,
    elevation: 4,
  },
  button: {
    shadowColor: colors.accent,
    shadowOffset: { width: 0, height: 10 },
    shadowOpacity: 0.4,
    shadowRadius: 20,
    elevation: 6,
  },
};

/** Eyebrow labels: mono, wide, small, uppercase. Used on every screen. */
export const label = {
  fontFamily: fonts.mono,
  fontSize: 9.5,
  letterSpacing: 1.2,
  textTransform: 'uppercase' as const,
  color: colors.inkSub,
};

/** Figures line up in columns only if they are tabular. */
export const figure = {
  fontFamily: fonts.mono,
  fontVariant: ['tabular-nums'] as const,
  color: colors.ink,
};

export const categoryColors: Record<string, string> = {
  'Software & Subscriptions': '#A78BFA',
  'Professional Services': '#4ADE80',
  Other: '#7E979E',
  'Meals & Entertainment': '#F0A861',
  'Office Supplies': '#F27FA5',
  Travel: '#6AA6F8',
};

export function categoryColor(cat?: string) {
  return categoryColors[cat || ''] || categoryColors.Other;
}
