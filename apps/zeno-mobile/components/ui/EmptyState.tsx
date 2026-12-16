import { StyleSheet, Text, View } from 'react-native';

import { colors, fonts } from '@/constants/theme';
import Button from '@/components/ui/Button';

type Props = {
  title: string;
  subtitle?: string;
  actionLabel?: string;
  onAction?: () => void;
};

export default function EmptyState({ title, subtitle, actionLabel, onAction }: Props) {
  return (
    <View style={styles.wrap}>
      <Text style={styles.title}>{title}</Text>
      {subtitle ? <Text style={styles.sub}>{subtitle}</Text> : null}
      {actionLabel && onAction ? (
        <Button title={actionLabel} variant="ghost" onPress={onAction} style={{ marginTop: 16, alignSelf: 'stretch' }} />
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: {
    alignItems: 'center',
    paddingVertical: 32,
    paddingHorizontal: 12,
  },
  title: {
    fontFamily: fonts.bodySemi,
    fontSize: 17,
    color: colors.ink,
    textAlign: 'center',
  },
  sub: {
    marginTop: 8,
    fontFamily: fonts.body,
    fontSize: 14,
    lineHeight: 21,
    color: colors.inkMuted,
    textAlign: 'center',
  },
});
