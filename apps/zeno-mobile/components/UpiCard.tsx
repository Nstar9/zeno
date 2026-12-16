import { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { Card } from '@/components/ui/Screen';
import { colors, fonts, radii } from '@/constants/theme';
import { zeno } from '@/lib/api';
import { formatCurrency } from '@/lib/format';

/**
 * What UPI costs, on the device the payments arrive on.
 *
 * The one number worth a glance is the headroom: under ₹1 lakh received in
 * a month nothing is charged, and a rupee over means every payment above
 * ₹2,000 that month carries a fee. A merchant can act on that while the
 * month is still running, and only if someone tells them.
 */

type Month = {
  received: number;
  received_from_customers: number;
  exemption: number | null;
  headroom: number;
  exempt: boolean;
  in_progress: boolean;
  estimated_fee: number;
  would_be_fee: number;
  would_be_chargeable_count: number;
  charged_seen: number;
  charges_seen_count: number;
};
type Upi = {
  applies: boolean;
  headline: string;
  note?: string;
  this_month: Month;
  last_month?: Month;
  rule: { rate_percent: number; applies_above: number; fee_cap: number; confirmed: boolean } | null;
  splits: { payer: string; payments: number; total: number }[];
} | null;

export default function UpiCard() {
  const [upi, setUpi] = useState<Upi>(null);

  const load = useCallback(async () => {
    try {
      const { data } = await zeno.stats.upi();
      setUpi(data?.this_month ? data : null);
    } catch {
      setUpi(null);
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  if (!upi) return null;
  const month = upi.this_month;
  const exemption = month.exemption || 0;
  const pct = exemption ? Math.min(1, month.received / exemption) : 0;
  const over = exemption > 0 && month.received >= exemption;
  const inr = (v: number) => formatCurrency(v, 'INR');

  return (
    <Card style={{ marginTop: 12, gap: 10 }}>
      <View style={styles.rowBetween}>
        <Text style={styles.h2}>UPI charges</Text>
        {upi.applies ? null : <Text style={styles.soon}>From 15 Oct</Text>}
      </View>

      <Text style={styles.headline}>{upi.headline}</Text>
      {upi.note ? <Text style={styles.p}>{upi.note}</Text> : null}

      {/* How much of the free allowance this month has used. */}
      {exemption > 0 ? (
        <View style={{ gap: 6 }}>
          <View style={styles.track}>
            <View style={[styles.fill, {
              width: `${Math.round(pct * 100)}%`,
              backgroundColor: over ? colors.danger : pct >= 0.85 ? colors.warn : colors.accent,
            }]} />
          </View>
          <View style={styles.rowBetween}>
            <Text style={styles.small}>{inr(month.received)} received</Text>
            <Text style={styles.small}>{over ? 'over the free limit' : `${inr(exemption)} stays free`}</Text>
          </View>
        </View>
      ) : null}

      <View style={styles.stats}>
        <View>
          <Text style={styles.statLabel}>{upi.applies ? 'This month' : 'Would cost'}</Text>
          <Text style={styles.statValue}>{inr(upi.applies ? month.estimated_fee : month.would_be_fee)}</Text>
        </View>
        <View>
          <Text style={styles.statLabel}>Payments over ₹2,000</Text>
          <Text style={styles.statValue}>{month.would_be_chargeable_count}</Text>
        </View>
        <View>
          <Text style={styles.statLabel}>From customers</Text>
          <Text style={styles.statValue}>{inr(month.received_from_customers)}</Text>
        </View>
      </View>

      {upi.last_month && upi.last_month.charges_seen_count > 0 ? (
        <Text style={styles.p}>
          Last month your provider took {inr(upi.last_month.charged_seen)}; the rule works out to{' '}
          {inr(upi.last_month.estimated_fee)}.
        </Text>
      ) : null}

      {upi.splits?.length ? (
        <View style={styles.flag}>
          <Text style={styles.flagText}>
            {upi.splits.length} payer{upi.splits.length === 1 ? '' : 's'} paid in parts that each sit under ₹2,000
            {' — '}{upi.splits.slice(0, 2).map((s) => `${s.payer} ${inr(s.total)}`).join(', ')}.
            {' '}The department reads the same UPI data, so a split that looks deliberate is visible there too.
          </Text>
        </View>
      ) : null}

      <Text style={styles.fine}>
        {upi.rule?.rate_percent}% on payments above {inr(upi.rule?.applies_above || 0)}, capped at{' '}
        {inr(upi.rule?.fee_cap || 0)}. Money from friends and family is never charged.
        {upi.rule?.confirmed === false ? ' This rule has not been confirmed against the circular yet.' : ''}
      </Text>
    </Card>
  );
}

const styles = StyleSheet.create({
  h2: { fontFamily: fonts.bodyBold, fontSize: 15.5, color: colors.ink },
  soon: { fontFamily: fonts.mono, fontSize: 9.5, letterSpacing: 1.1, textTransform: 'uppercase', color: colors.accentText },
  headline: { fontFamily: fonts.bodySemi, fontSize: 14.5, lineHeight: 21, color: colors.ink },
  p: { fontFamily: fonts.body, fontSize: 13, lineHeight: 19, color: colors.inkMuted },
  small: { fontFamily: fonts.body, fontSize: 11.5, color: colors.inkSub },
  fine: { fontFamily: fonts.body, fontSize: 11.5, lineHeight: 17, color: colors.inkSub },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 10 },
  track: { height: 7, borderRadius: 999, backgroundColor: colors.lineStrong, overflow: 'hidden' },
  fill: { height: '100%', borderRadius: 999 },
  stats: { flexDirection: 'row', flexWrap: 'wrap', gap: 18 },
  statLabel: { fontFamily: fonts.mono, fontSize: 9, letterSpacing: 1, textTransform: 'uppercase', color: colors.inkSub },
  statValue: { fontFamily: fonts.mono, fontSize: 14, color: colors.ink, marginTop: 4 },
  flag: {
    padding: 11,
    borderRadius: radii.md,
    backgroundColor: colors.surfaceSunken,
    borderWidth: 1,
    borderColor: colors.line,
  },
  flagText: { fontFamily: fonts.body, fontSize: 12.5, lineHeight: 18, color: colors.inkMuted },
});
