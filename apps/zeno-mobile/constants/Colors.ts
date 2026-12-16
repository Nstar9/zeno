import { zenoColors } from '@zeno/design-tokens';

const tintColorLight = zenoColors.accent;
const tintColorDark = zenoColors.accent;

export default {
  light: {
    text: zenoColors.ink,
    background: zenoColors.surfaceMuted,
    card: zenoColors.surface,
    tint: tintColorLight,
    tabIconDefault: '#9AA8AA',
    tabIconSelected: tintColorLight,
    muted: zenoColors.inkMuted,
    line: zenoColors.line,
    accentSoft: zenoColors.accentSoft,
  },
  dark: {
    text: '#EAF4F2',
    background: '#0C1E20',
    card: '#132428',
    tint: tintColorDark,
    tabIconDefault: '#6C868D',
    tabIconSelected: tintColorDark,
    muted: '#8FA8B0',
    line: 'rgba(255,255,255,0.08)',
    accentSoft: 'rgba(14,140,128,0.18)',
  },
};
