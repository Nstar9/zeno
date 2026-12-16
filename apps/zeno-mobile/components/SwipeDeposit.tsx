import { useRef } from 'react';
import { Animated, PanResponder, StyleSheet, Text, View } from 'react-native';

import { colors, fonts, radii } from '@/constants/theme';

/**
 * "Is this money business income?", asked the way a phone asks.
 *
 * Nearly every answer is one of two: a customer paid me, or I moved my own
 * money. Those two are the swipe. Everything else -- a refund, salary,
 * a loan -- stays on buttons underneath, because a gesture that can only
 * express the common answers must not be the only way to answer, and
 * because swipe alone is unreachable for anyone driving the phone with
 * assistive technology.
 *
 * Nothing is sent until the card is released past the threshold, and the
 * card returns home if it is not, so a stray scroll cannot classify a
 * deposit. Getting this wrong inflates someone's tax set-aside.
 */

const THRESHOLD = 96;

type Props = {
  name: string;
  amountText: string;
  meta?: string;
  onClassify: (flow: 'income' | 'transfer') => void;
  children?: React.ReactNode;
};

export default function SwipeDeposit({ name, amountText, meta, onClassify, children }: Props) {
  const pan = useRef(new Animated.ValueXY()).current;
  const decided = useRef(false);

  const responder = useRef(
    PanResponder.create({
      // Only take over once the movement is clearly sideways, so the list
      // still scrolls normally under the finger.
      onMoveShouldSetPanResponder: (_e, g) =>
        Math.abs(g.dx) > 12 && Math.abs(g.dx) > Math.abs(g.dy) * 1.5,
      onPanResponderMove: Animated.event([null, { dx: pan.x }], { useNativeDriver: false }),
      onPanResponderRelease: (_e, g) => {
        if (decided.current) return;
        if (Math.abs(g.dx) < THRESHOLD) {
          Animated.spring(pan, { toValue: { x: 0, y: 0 }, useNativeDriver: false, bounciness: 6 }).start();
          return;
        }
        decided.current = true;
        const flow = g.dx > 0 ? 'income' : 'transfer';
        Animated.timing(pan, {
          toValue: { x: g.dx > 0 ? 500 : -500, y: 0 },
          duration: 180,
          useNativeDriver: false,
        }).start(() => onClassify(flow));
      },
      onPanResponderTerminate: () => {
        Animated.spring(pan, { toValue: { x: 0, y: 0 }, useNativeDriver: false }).start();
      },
    }),
  ).current;

  const rotate = pan.x.interpolate({
    inputRange: [-300, 0, 300],
    outputRange: ['-7deg', '0deg', '7deg'],
    extrapolate: 'clamp',
  });
  const incomeOpacity = pan.x.interpolate({
    inputRange: [0, THRESHOLD], outputRange: [0, 1], extrapolate: 'clamp',
  });
  const ownOpacity = pan.x.interpolate({
    inputRange: [-THRESHOLD, 0], outputRange: [1, 0], extrapolate: 'clamp',
  });

  return (
    <View style={styles.wrap}>
      {/* What releasing here would mean, revealed as the card moves. */}
      <Animated.View style={[styles.verdict, styles.left, { opacity: ownOpacity }]}>
        <Text style={[styles.verdictText, { color: colors.inkMuted }]}>My own money</Text>
      </Animated.View>
      <Animated.View style={[styles.verdict, styles.right, { opacity: incomeOpacity }]}>
        <Text style={[styles.verdictText, { color: colors.accentText }]}>Business income</Text>
      </Animated.View>

      <Animated.View
        {...responder.panHandlers}
        style={[styles.card, { transform: [{ translateX: pan.x }, { rotate }] }]}>
        <View style={styles.row}>
          <Text style={styles.name} numberOfLines={2}>{name}</Text>
          <Text style={styles.amount}>{amountText}</Text>
        </View>
        {meta ? <Text style={styles.meta}>{meta}</Text> : null}
        {children}
      </Animated.View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { marginTop: 12, justifyContent: 'center' },
  card: {
    backgroundColor: colors.surfaceRaised,
    borderRadius: radii.lg,
    borderWidth: 1,
    borderColor: colors.lineStrong,
    padding: 14,
    gap: 6,
  },
  row: { flexDirection: 'row', justifyContent: 'space-between', gap: 12, alignItems: 'flex-start' },
  name: { flex: 1, fontFamily: fonts.bodySemi, fontSize: 14.5, color: colors.ink },
  amount: { fontFamily: fonts.mono, fontSize: 14, color: colors.ink },
  meta: { fontFamily: fonts.body, fontSize: 12.5, lineHeight: 18, color: colors.inkMuted },
  verdict: {
    position: 'absolute',
    top: 0, bottom: 0,
    justifyContent: 'center',
    paddingHorizontal: 18,
  },
  left: { left: 0 },
  right: { right: 0 },
  verdictText: {
    fontFamily: fonts.mono,
    fontSize: 10,
    letterSpacing: 1.1,
    textTransform: 'uppercase',
  },
});
