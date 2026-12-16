import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';

import { colors, fonts } from '@/constants/theme';
import ZenoLogo from '@/components/ZenoLogo';

export default function LoadingScreen({ label = 'Loading…' }: { label?: string }) {
  return (
    <View style={styles.wrap}>
      <ZenoLogo size="lg" />
      <ActivityIndicator color={colors.accent} size="large" style={{ marginTop: 24 }} />
      <Text style={styles.label}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.bg,
    gap: 8,
  },
  label: {
    marginTop: 8,
    fontFamily: fonts.body,
    fontSize: 14,
    color: colors.inkMuted,
  },
});
