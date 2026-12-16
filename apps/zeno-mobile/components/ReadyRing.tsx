import { useEffect, useRef } from 'react';
import { Animated, Easing, StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, Defs, LinearGradient, Stop } from 'react-native-svg';

import { colors, fonts } from '@/constants/theme';

/**
 * How close a month is to closing, as one figure.
 *
 * A month is either ready or it is not, but "not" has a shape: two things
 * left is nearly there and twenty is not, and a list does not say which at
 * a glance. The ring does, and it is the first thing on the screen.
 *
 * The arc animates from empty on mount so the number is read as progress
 * rather than as a score.
 */

const AnimatedCircle = Animated.createAnimatedComponent(Circle);

type Props = {
  /** 0–1. */
  ready: number;
  size?: number;
  stroke?: number;
  label?: string;
};

export default function ReadyRing({ ready, size = 96, stroke = 7, label = 'Ready' }: Props) {
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const clamped = Math.max(0, Math.min(1, Number.isFinite(ready) ? ready : 0));

  const progress = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    Animated.timing(progress, {
      toValue: clamped,
      duration: 1100,
      easing: Easing.bezier(0.2, 0.8, 0.2, 1),
      // strokeDashoffset is not a transform or opacity, so it cannot run on
      // the native driver.
      useNativeDriver: false,
    }).start();
  }, [clamped, progress]);

  const offset = progress.interpolate({
    inputRange: [0, 1],
    outputRange: [circumference, 0],
  });

  return (
    <View style={{ width: size, height: size }}>
      <Svg width={size} height={size} style={styles.rotated}>
        <Defs>
          <LinearGradient id="ready" x1="0" y1="0" x2="1" y2="1">
            <Stop offset="0" stopColor={colors.accentText} />
            <Stop offset="1" stopColor={colors.accent} />
          </LinearGradient>
        </Defs>
        <Circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke={colors.lineStrong}
          strokeWidth={stroke}
          fill="none"
        />
        <AnimatedCircle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke="url(#ready)"
          strokeWidth={stroke}
          strokeLinecap="round"
          fill="none"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
        />
      </Svg>
      <View style={styles.middle} pointerEvents="none">
        <Text style={styles.percent}>{Math.round(clamped * 100)}</Text>
        <Text style={styles.label}>{label}</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  rotated: { transform: [{ rotate: '-90deg' }] },
  middle: {
    position: 'absolute',
    top: 0, right: 0, bottom: 0, left: 0,
    alignItems: 'center',
    justifyContent: 'center',
  },
  percent: {
    fontFamily: fonts.displayExtra,
    fontSize: 26,
    color: colors.ink,
    letterSpacing: -1,
  },
  label: {
    fontFamily: fonts.mono,
    fontSize: 9,
    letterSpacing: 1,
    textTransform: 'uppercase',
    color: colors.inkMuted,
    marginTop: 1,
  },
});
