import { Image, StyleSheet, Text, View, ViewStyle } from 'react-native';
import Svg, { Path } from 'react-native-svg';

import { colors, fonts, radii } from '@/constants/theme';

type Props = {
  size?: 'sm' | 'md' | 'lg';
  showWordmark?: boolean;
  variant?: 'light' | 'dark';
  style?: ViewStyle;
};

const sizes = {
  sm: { box: 28, svg: 16, font: 17, radius: 8 },
  md: { box: 34, svg: 20, font: 22, radius: 9 },
  lg: { box: 44, svg: 26, font: 28, radius: 11 },
};

export function ZenoMark({ size = 'md' }: { size?: 'sm' | 'md' | 'lg' }) {
  const s = sizes[size];
  return (
    <View style={[styles.mark, { width: s.box, height: s.box, borderRadius: s.radius }]}>
      <Svg width={s.svg} height={s.svg} viewBox="0 0 56 56" fill="none">
        <Path d="M17 21 H39" stroke="#fff" strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" />
        <Path d="M19 31 l6 6 l13 -14" stroke="#fff" strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" />
      </Svg>
    </View>
  );
}

export default function ZenoLogo({ size = 'md', showWordmark = true, variant = 'light', style }: Props) {
  const s = sizes[size];
  const wordColor = variant === 'dark' ? colors.panelText : colors.ink;

  return (
    <View style={[styles.row, style]}>
      <ZenoMark size={size} />
      {showWordmark && (
        <Text style={[styles.wordmark, { fontSize: s.font, color: wordColor }]}>Zeno</Text>
      )}
    </View>
  );
}

export function ZenoIconImage({ size = 64 }: { size?: number }) {
  return (
    <Image
      source={require('@/assets/images/icon.png')}
      style={{ width: size, height: size, borderRadius: size * 0.22 }}
      resizeMode="cover"
    />
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 11 },
  mark: {
    backgroundColor: colors.accentLight,
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: colors.accent,
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.45,
    shadowRadius: 10,
    elevation: 4,
  },
  wordmark: {
    fontFamily: fonts.display,
    letterSpacing: -0.4,
  },
});
