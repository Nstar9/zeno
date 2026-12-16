import { zenoColors, zenoRadii, zenoSpacing } from '@zeno/design-tokens';
import { StyleSheet } from 'react-native';

import Colors from '@/constants/Colors';

export function useTheme(scheme: 'light' | 'dark' = 'light') {
  return Colors[scheme];
}

export const shared = StyleSheet.create({
  screen: {
    flex: 1,
    padding: zenoSpacing.lg,
  },
  card: {
    backgroundColor: '#fff',
    borderRadius: zenoRadii.lg,
    padding: zenoSpacing.lg,
    borderWidth: 1,
    borderColor: zenoColors.line,
  },
  title: {
    fontSize: 28,
    fontWeight: '700',
    color: zenoColors.ink,
    letterSpacing: -0.5,
  },
  subtitle: {
    fontSize: 15,
    lineHeight: 22,
    color: zenoColors.inkMuted,
    marginTop: 6,
  },
  primaryBtn: {
    backgroundColor: zenoColors.accentDark,
    borderRadius: zenoRadii.md,
    paddingVertical: 14,
    paddingHorizontal: 20,
    alignItems: 'center',
  },
  primaryBtnText: {
    color: '#fff',
    fontWeight: '700',
    fontSize: 16,
  },
  monoBadge: {
    fontSize: 10,
    fontWeight: '600',
    letterSpacing: 1,
    textTransform: 'uppercase',
    color: zenoColors.accent,
  },
});
