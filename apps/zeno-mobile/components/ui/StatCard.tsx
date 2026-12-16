import { StyleSheet, Text, View } from 'react-native';

import { colors, categoryColor, fonts, radii } from '@/constants/theme';

type Props = {
  label: string;
  value: string;
  hint?: string;
  accent?: string;
};

export function StatCard({ label, value, hint, accent }: Props) {
  return (
    <View style={[styles.card, accent ? { borderColor: `${accent}40` } : null]}>
      <Text style={styles.label}>{label}</Text>
      <Text style={[styles.value, accent ? { color: accent } : null]}>{value}</Text>
      {hint ? <Text style={styles.hint}>{hint}</Text> : null}
    </View>
  );
}

export function CategoryPill({ category }: { category?: string }) {
  const c = categoryColor(category);
  return (
    <View style={[styles.pill, { backgroundColor: `${c}1A`, borderColor: `${c}40` }]}>
      <Text style={[styles.pillText, { color: c }]}>{category || 'Other'}</Text>
    </View>
  );
}

export function MonoBadge({ children }: { children: string }) {
  return <Text style={styles.badge}>{children}</Text>;
}

export function PageTitle({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <View style={{ marginBottom: 20 }}>
      <Text style={styles.title}>{title}</Text>
      {subtitle ? <Text style={styles.subtitle}>{subtitle}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    flex: 1,
    backgroundColor: colors.surfaceSunken,
    borderRadius: radii.lg,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 16,
  },
  label: {
    fontFamily: fonts.mono,
    fontSize: 10,
    letterSpacing: 1,
    textTransform: 'uppercase',
    color: colors.inkSub,
  },
  value: {
    marginTop: 8,
    fontFamily: fonts.displayExtra,
    fontSize: 26,
    color: colors.ink,
    letterSpacing: -0.5,
  },
  hint: {
    marginTop: 4,
    fontFamily: fonts.body,
    fontSize: 12,
    color: colors.inkMuted,
  },
  pill: {
    alignSelf: 'flex-start',
    borderWidth: 1,
    borderRadius: radii.pill,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  pillText: { fontFamily: fonts.bodySemi, fontSize: 12 },
  badge: {
    fontFamily: fonts.mono,
    fontSize: 10,
    letterSpacing: 1.2,
    textTransform: 'uppercase',
    color: colors.accentText,
    marginBottom: 8,
  },
  title: {
    fontFamily: fonts.displayExtra,
    fontSize: 28,
    color: colors.ink,
    letterSpacing: -0.6,
  },
  subtitle: {
    marginTop: 6,
    fontFamily: fonts.body,
    fontSize: 15,
    lineHeight: 22,
    color: colors.inkMuted,
  },
});
