import { ReactNode } from 'react';
import { ScrollView, ScrollViewProps, StyleSheet, View, ViewStyle } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { colors, spacing } from '@/constants/theme';

type Props = ScrollViewProps & {
  children: ReactNode;
  padded?: boolean;
  style?: ViewStyle;
  safe?: boolean;
};

export function Screen({ children, padded = true, safe = true, style, contentContainerStyle, ...rest }: Props) {
  const body = (
    <ScrollView
      {...rest}
      style={[styles.screen, style]}
      contentContainerStyle={[padded && styles.padded, contentContainerStyle]}
      keyboardShouldPersistTaps="handled"
      showsVerticalScrollIndicator={false}>
      {children}
    </ScrollView>
  );

  if (safe) {
    return <SafeAreaView style={styles.safe}>{body}</SafeAreaView>;
  }
  return body;
}

export function Card({ children, style }: { children: ReactNode; style?: ViewStyle }) {
  return <View style={[styles.card, style]}>{children}</View>;
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.bg },
  screen: { flex: 1, backgroundColor: colors.bg },
  padded: { padding: spacing.x2, paddingBottom: 40 },
  card: {
    backgroundColor: colors.surface,
    // A card lifts off the screen; a tile inside one recedes (theme.ts).

    borderRadius: 16,
    borderWidth: 1,
    borderColor: colors.line,
    padding: spacing.lg,
  },
});
