import * as Linking from 'expo-linking';
import { useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, RefreshControl, StyleSheet, Text, View } from 'react-native';

import SwipeDeposit from '@/components/SwipeDeposit';
import UpiCard from '@/components/UpiCard';
import Button from '@/components/ui/Button';
import { Card, Screen } from '@/components/ui/Screen';
import { PageTitle } from '@/components/ui/StatCard';
import { colors, fonts, radii } from '@/constants/theme';
import { zeno } from '@/lib/api';
import { formatCurrency, formatDate } from '@/lib/format';

/**
 * What to set aside, with the working: the same estimate the web shows, in the
 * customer's own tax year, scheme and currency. Deposits Zeno is unsure about
 * are classified here too, because that is what makes the number sharper.
 */

type Estimate = {
  year_label: string;
  form: string;
  currency: string;
  payment_name: string;
  business_income: number;
  gross_receipts?: number;
  potential_deductions: number;
  estimated_net_profit: number;
  actual_net_profit?: number;
  estimated_tax?: number;
  tds_credit?: number;
  estimated_set_aside: number;
  set_aside_rate: number;
  rate_is_effective?: boolean;
  scheme?: { section?: string | null; reason?: string | null; deemed_profit?: number } | null;
  working?: { note?: string | null } | null;
  next_payment_due?: { due_date: string; days_away: number; label: string; payment_name: string; covers: string; cumulative_share?: number } | null;
  gst?: { registered: boolean; input_credit: number; invoices_with_gstin: number; invoices_with_tax: number } | null;
  disclaimer: string;
};
type Review = { id: string; name?: string; amount: number; date?: string | null; reason?: string };

const FLOWS = [
  { id: 'income', label: 'Business income' },
  { id: 'transfer', label: 'My own money' },
  { id: 'refund', label: 'A refund' },
  { id: 'payroll', label: 'Salary' },
  { id: 'other', label: 'Something else' },
];
const WEB_URL = 'https://zeno.example.com';

export default function TaxScreen() {
  const [estimate, setEstimate] = useState<Estimate | null>(null);
  const [review, setReview] = useState<Review[]>([]);
  const [locked, setLocked] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [est, inc] = await Promise.all([zeno.stats.taxEstimate(), zeno.stats.income()]);
      setEstimate(est.data);
      setReview(inc.data.needs_review || []);
      setLocked(false);
    } catch (err) {
      if ((err as { response?: { status?: number } })?.response?.status === 403) setLocked(true);
    } finally {
      setLoading(false);
    }
  }, []);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  const classify = async (id: string, flow: string) => {
    setSaving(id);
    setReview((rows) => rows.filter((r) => r.id !== id));
    try {
      await zeno.bank.setFlow(id, flow);
      const { data } = await zeno.stats.taxEstimate();
      setEstimate(data);
    } catch {
      load();
    } finally {
      setSaving(null);
    }
  };

  if (locked) {
    return (
      <Screen>
        <PageTitle title="Tax" subtitle="Know what to set aside, before it is due." />
        <Card style={{ gap: 10 }}>
          <Text style={styles.h}>Estimated tax set-aside is part of Zeno Tax.</Text>
          <Text style={styles.p}>Connect your bank or upload a statement and Zeno works out what you earned, what you can deduct, and roughly what to put aside for each deadline.</Text>
          <Button title="See Zeno Tax on zeno.example.com" onPress={() => Linking.openURL(`${WEB_URL}/pricing`)} />
        </Card>
      </Screen>
    );
  }

  const c = estimate?.currency || 'USD';
  const fmt = (v?: number | null) => formatCurrency(v ?? 0, c);
  const due = estimate?.next_payment_due;

  return (
    <Screen refreshControl={<RefreshControl refreshing={loading} onRefresh={load} tintColor={colors.accent} />}>
      <PageTitle title="Tax" subtitle={estimate ? `Estimated set-aside for ${estimate.year_label} (${estimate.form}). Not a filing, and not tax advice.` : 'Working it out…'} />

      {estimate ? (
        <>
          <Card style={{ gap: 12 }}>
            <Text style={styles.label}>Estimated set-aside</Text>
            <Text style={styles.big}>{fmt(estimate.estimated_set_aside)}</Text>
            <Text style={styles.p}>
              {estimate.working?.note
                ? estimate.working.note
                : estimate.rate_is_effective
                  ? `an effective ${Math.round(estimate.set_aside_rate * 1000) / 10}% of taxable profit`
                  : `at ${Math.round(estimate.set_aside_rate * 100)}% of net profit`}
            </Text>
            <View style={styles.stats}>
              {[
                ['Income', estimate.business_income],
                ['Deductions', estimate.potential_deductions],
                [estimate.scheme?.deemed_profit ? 'Deemed profit' : 'Net profit', estimate.estimated_net_profit],
              ].map(([label, v]) => (
                <View key={String(label)}>
                  <Text style={styles.label}>{label}</Text>
                  <Text style={styles.stat}>{fmt(v as number)}</Text>
                </View>
              ))}
            </View>
            {estimate.tds_credit ? (
              <Text style={styles.p}>
                Estimated tax {fmt(estimate.estimated_tax)}, less {fmt(estimate.tds_credit)} your clients already deducted as TDS.
              </Text>
            ) : null}
            {estimate.scheme?.reason ? <Text style={styles.p}>{estimate.scheme.reason}</Text> : null}
          </Card>

          {due ? (
            <Card style={{ marginTop: 12, gap: 4 }}>
              <Text style={styles.h2}>{due.label} {due.payment_name} — {formatDate(due.due_date)}</Text>
              <Text style={[styles.p, due.days_away <= 21 && { color: colors.danger }]}>
                {due.days_away === 0 ? 'Due today' : `${due.days_away} days away`} · covers {due.covers}
                {due.cumulative_share && due.cumulative_share < 1 ? ` · ${Math.round(due.cumulative_share * 100)}% of the year's estimate due by then` : ''}
              </Text>
            </Card>
          ) : null}

          <UpiCard />

          {estimate.gst ? (
            <Card style={{ marginTop: 12, gap: 6 }}>
              <Text style={styles.h2}>GST</Text>
              <Text style={styles.p}>
                {estimate.gst.registered ? 'GSTR-3B is due on the 20th of each month. ' : 'Not GST-registered, as far as Zeno knows. '}
                Input credit available: {fmt(estimate.gst.input_credit)} from {estimate.gst.invoices_with_gstin} of {estimate.gst.invoices_with_tax} invoices with a GSTIN.
              </Text>
            </Card>
          ) : null}

          {review.length > 0 ? (
            <Card style={{ marginTop: 12 }}>
              <View style={styles.rowBetween}>
                <Text style={styles.h2}>{review.length} deposit{review.length === 1 ? '' : 's'} Zeno is unsure about</Text>
                <Text style={styles.swipeHint}>Swipe</Text>
              </View>
              <Text style={styles.p}>
                Counted as income right now. Swipe right if a customer paid you, left if you moved your own money — or pick from the rest.
              </Text>
              {review.map((row) => (
                <SwipeDeposit
                  key={row.id}
                  name={row.name || 'Deposit'}
                  amountText={fmt(row.amount)}
                  meta={`${row.date ? `${formatDate(row.date)} · ` : ''}${row.reason || ''}`}
                  onClassify={(flow) => classify(row.id, flow)}>
                  <View style={styles.choices}>
                    {FLOWS.filter((f) => f.id !== 'income' && f.id !== 'transfer').map((f) => (
                      <Pressable key={f.id} disabled={saving === row.id} onPress={() => classify(row.id, f.id)}
                        style={[styles.choice, saving === row.id && { opacity: 0.5 }]}>
                        <Text style={styles.choiceText}>{f.label}</Text>
                      </Pressable>
                    ))}
                  </View>
                </SwipeDeposit>
              ))}
            </Card>
          ) : null}

          <Text style={[styles.p, { fontSize: 12, marginTop: 16 }]}>{estimate.disclaimer}</Text>
        </>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  h: { fontFamily: fonts.display, fontSize: 19, color: colors.ink },
  h2: { fontFamily: fonts.bodyBold, fontSize: 15.5, color: colors.ink },
  p: { fontFamily: fonts.body, fontSize: 14, lineHeight: 21, color: colors.inkMuted },
  label: { fontFamily: fonts.mono, fontSize: 9, letterSpacing: 1, textTransform: 'uppercase', color: colors.inkSub },
  big: { fontFamily: fonts.display, fontSize: 40, color: colors.accent, letterSpacing: -1 },
  stats: { flexDirection: 'row', flexWrap: 'wrap', gap: 18 },
  stat: { fontFamily: fonts.mono, fontSize: 15, color: colors.ink, marginTop: 4 },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', gap: 12, alignItems: 'flex-start' },
  vendor: { flex: 1, fontFamily: fonts.bodySemi, fontSize: 14.5, color: colors.ink },
  reviewRow: { paddingTop: 14, marginTop: 10, borderTopWidth: 1, borderTopColor: colors.line, gap: 6 },
  choices: { flexDirection: 'row', flexWrap: 'wrap', gap: 7, marginTop: 8 },
  swipeHint: { fontFamily: fonts.mono, fontSize: 9.5, letterSpacing: 1.1, textTransform: 'uppercase', color: colors.accentText },
  choice: { paddingVertical: 8, paddingHorizontal: 12, borderRadius: radii.sm, borderWidth: 1, borderColor: colors.lineStrong, backgroundColor: colors.surface },
  choiceOn: { borderColor: colors.accentBorder, backgroundColor: colors.accentSoft },
  choiceText: { fontFamily: fonts.bodySemi, fontSize: 13, color: colors.inkMuted },
});
