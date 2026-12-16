import * as Linking from 'expo-linking';
import { useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { RefreshControl, StyleSheet, Text, View } from 'react-native';

import ReadyRing from '@/components/ReadyRing';
import RequestList, { RequestItem } from '@/components/close/RequestList';
import Button from '@/components/ui/Button';
import { Card, Screen } from '@/components/ui/Screen';
import { PageTitle } from '@/components/ui/StatCard';
import { colors, fonts, radii } from '@/constants/theme';
import { zeno } from '@/lib/api';
import { formatCurrency, formatDate, monthLabel } from '@/lib/format';

/**
 * The customer's month: what stands between it and a clean close, and the
 * questions Zeno needs answered. This is the screen a phone is for -- the
 * reviewer's month gets closed by the customer answering these from wherever
 * they are.
 */

type Period = {
  id: string;
  period_start: string;
  status: 'open' | 'in_review' | 'closed';
  blocking_open: number;
  closed_at?: string | null;
  late_changes?: number;
  totals?: { income?: number; expenses?: number; potential_deductions?: number };
  agent?: { last_sent_at?: string | null; next_send_at?: string | null; reminders_stopped?: boolean } | null;
};
type Request = { counts: { open: number; answered: number; settled: number }; items: RequestItem[] } | null;
type Owed = { outstanding: number; overdue: number; overdue_count: number; open_count: number;
  invoices: { id: string; number: string; customer: string; due_date: string; outstanding: number; overdue: boolean; currency: string }[] };

const STATUS: Record<Period['status'], string> = { open: 'Open', in_review: 'With your reviewer', closed: 'Closed' };
const WEB_URL = 'https://zeno.example.com';

function previousMonth() {
  const now = new Date();
  const d = new Date(now.getFullYear(), now.getMonth() - 1, 1);
  return { year: d.getFullYear(), month: d.getMonth() + 1, iso: `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-01` };
}

/** How much of this month is done, 0-1.
 *
 * Counted from the questions when there are any -- they are the work the
 * customer can actually move -- and from whether anything is blocking when
 * there are none. A closed month is finished by definition.
 */
function readiness(period: Period, request: Request) {
  if (period.status === 'closed') return 1;
  const items = request?.items ?? [];
  if (items.length) {
    const settled = items.filter((i) => i.status === 'settled').length;
    return settled / items.length;
  }
  return period.blocking_open ? 0.35 : 0.9;
}

export default function MonthScreen() {
  const [periods, setPeriods] = useState<Period[]>([]);
  const [selected, setSelected] = useState<Period | null>(null);
  const [request, setRequest] = useState<Request>(null);
  const [owed, setOwed] = useState<Owed | null>(null);
  const [currency, setCurrency] = useState('USD');
  const [locked, setLocked] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const loadPeriod = useCallback(async (id: string) => {
    const [detail, req] = await Promise.all([
      zeno.close.period(id),
      zeno.close.request(id).catch(() => ({ data: { request: null } })),
    ]);
    setSelected(detail.data);
    setRequest(req.data?.request || null);
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [list, plan, rec] = await Promise.all([
        zeno.close.periods(), zeno.account.plan().catch(() => ({ data: null })), zeno.invoices.receivables().catch(() => ({ data: null })),
      ]);
      setCurrency(plan.data?.currency || 'USD');
      setOwed(rec.data);
      const rows: Period[] = list.data.periods || [];
      setPeriods(rows);
      setLocked(false);
      if (rows[0]) await loadPeriod(rows[0].id);
      else { setSelected(null); setRequest(null); }
    } catch (err) {
      if ((err as { response?: { status?: number } })?.response?.status === 403) setLocked(true);
    } finally {
      setLoading(false);
    }
  }, [loadPeriod]);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  const act = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    try {
      await fn();
      await load();
    } finally {
      setBusy(false);
    }
  };

  const onAnswer = async (itemId: string, body: Record<string, unknown>) => {
    const { data } = await zeno.close.answerItem(itemId, body);
    setRequest(data.request);
    if (selected) await loadPeriod(selected.id);
  };

  const onUpload = async (itemId: string, file: { uri: string; name: string; type: string }) => {
    const form = new FormData();
    form.append('file', file as unknown as Blob);
    const { data } = await zeno.close.itemEvidence(itemId, form);
    setRequest(data.request);
    if (selected) await loadPeriod(selected.id);
  };

  if (locked) {
    return (
      <Screen>
        <PageTitle title="Books" subtitle="Your month, closed properly." />
        <Card style={{ gap: 10 }}>
          <Text style={styles.h}>The monthly close is part of Zeno Books.</Text>
          <Text style={styles.p}>A reviewer checks every month, Zeno chases what is missing, and the month is signed off — so your books are ready for your accountant without you doing the bookkeeping.</Text>
          <Button title="See Zeno Books on zeno.example.com" onPress={() => Linking.openURL(`${WEB_URL}/books`)} />
        </Card>
      </Screen>
    );
  }

  const prev = previousMonth();
  const prevOpened = periods.some((p) => p.period_start === prev.iso);
  const openQuestions = request?.counts.open || 0;
  const askable = request && selected?.status !== 'closed' && request.items.some((i) => i.status !== 'settled');

  return (
    <Screen refreshControl={<RefreshControl refreshing={loading} onRefresh={load} tintColor={colors.accent} />}>
      <PageTitle title="Books" subtitle="Each month is checked, completed and signed off by your reviewer." />

      {!loading && !prevOpened ? (
        <Button title={`Start ${monthLabel(prev.iso)}`} loading={busy}
          onPress={() => act(() => zeno.close.openPeriod(prev.year, prev.month))} style={{ marginBottom: 14 }} />
      ) : null}

      {!loading && periods.length === 0 ? (
        <Card><Text style={styles.p}>No months started yet. Start last month and Zeno will list everything that needs attention before it can close.</Text></Card>
      ) : null}

      {selected ? (
        <>
          <Card style={{ gap: 12 }}>
            <View style={styles.rowBetween}>
              <Text style={styles.h}>{monthLabel(selected.period_start)}</Text>
              <View style={[styles.pill, selected.status === 'closed' && styles.pillClosed, selected.status === 'in_review' && styles.pillReview]}>
                <Text style={styles.pillText}>{STATUS[selected.status]}</Text>
              </View>
            </View>

            {/* How close this month is to closing, at a glance. Two items
                left and twenty read the same in a list; they do not here. */}
            <View style={styles.ringRow}>
              <ReadyRing ready={readiness(selected, request)} />
              <View style={{ flex: 1, gap: 4 }}>
                <Text style={styles.ringHead}>
                  {selected.status === 'closed'
                    ? 'Signed off'
                    : selected.blocking_open
                      ? `${selected.blocking_open} to fix before this can close`
                      : 'Nothing blocking'}
                </Text>
                <Text style={styles.p}>
                  {openQuestions > 0
                    ? `${openQuestions} of them ${openQuestions === 1 ? 'is a question' : 'are questions'} only you can answer.`
                    : selected.status === 'closed'
                      ? 'These numbers will not change unless the month is reopened.'
                      : 'Your reviewer can sign this month off once it has ended.'}
                </Text>
              </View>
            </View>
            <View style={styles.stats}>
              {[['Income', selected.totals?.income], ['Expenses', selected.totals?.expenses], ['Deductions', selected.totals?.potential_deductions]].map(([label, v]) => (
                <View key={String(label)}>
                  <Text style={styles.statLabel}>{label}</Text>
                  <Text style={styles.statValue}>{formatCurrency((v as number) ?? 0, currency)}</Text>
                </View>
              ))}
            </View>
            {selected.status === 'closed' ? (
              <Text style={styles.p}>
                Signed off {selected.closed_at ? formatDate(selected.closed_at.slice(0, 10)) : ''}. These numbers will not change unless the month is reopened.
                {selected.late_changes ? ` ${selected.late_changes} change${selected.late_changes === 1 ? ' was' : 's were'} added after sign-off — your reviewer will see them.` : ''}
              </Text>
            ) : (
              <>
                {selected.agent?.next_send_at && !selected.agent.reminders_stopped ? (
                  <Text style={styles.p}>
                    Zeno will remind you on {formatDate(selected.agent.next_send_at.slice(0, 10))} if anything is still open.
                  </Text>
                ) : null}
                <View style={styles.row}>
                  <Button title="Check again" variant="secondary" loading={busy} onPress={() => act(() => zeno.close.refresh(selected.id))} style={{ flexGrow: 1 }} />
                  {selected.status === 'open' ? (
                    <Button title="Send to my reviewer" loading={busy} onPress={() => act(() => zeno.close.submit(selected.id))} style={{ flexGrow: 1 }} />
                  ) : null}
                </View>
              </>
            )}
          </Card>

          {askable ? (
            <Card style={{ marginTop: 12, paddingTop: 12, paddingBottom: 4 }}>
              <Text style={styles.h2}>
                {openQuestions === 0 ? 'Everything Zeno asked is answered' : openQuestions === 1 ? 'Zeno needs 1 answer from you' : `Zeno needs ${openQuestions} answers from you`}
              </Text>
              <RequestList items={request!.items} onAnswer={onAnswer} onUpload={onUpload} />
            </Card>
          ) : null}
        </>
      ) : null}

      {owed && owed.open_count > 0 ? (
        <Card style={{ marginTop: 12, gap: 6 }}>
          <Text style={styles.h2}>Who owes you</Text>
          <View style={styles.stats}>
            <View><Text style={styles.statLabel}>Outstanding</Text><Text style={styles.statValue}>{formatCurrency(owed.outstanding, currency)}</Text></View>
            <View><Text style={styles.statLabel}>Overdue</Text><Text style={[styles.statValue, owed.overdue > 0 && { color: colors.danger }]}>{formatCurrency(owed.overdue, currency)}</Text></View>
          </View>
          {owed.invoices.slice(0, 5).map((inv) => (
            <View key={inv.id} style={[styles.rowBetween, { paddingTop: 8, borderTopWidth: 1, borderTopColor: colors.line }]}>
              <Text style={[styles.p, { flex: 1 }]} numberOfLines={1}>
                {inv.number} · {inv.customer}{inv.overdue ? ' · overdue' : ` · due ${formatDate(inv.due_date)}`}
              </Text>
              <Text style={[styles.statValue, { marginTop: 0 }]} numberOfLines={1}>
                {formatCurrency(inv.outstanding, inv.currency)}
              </Text>
            </View>
          ))}
          <Text style={[styles.p, { fontSize: 12 }]}>Deposits that match an invoice are recorded on their own. Send and manage invoices on zeno.example.com.</Text>
        </Card>
      ) : null}

      {periods.length > 1 ? (
        <Card style={{ marginTop: 12 }}>
          <Text style={styles.h2}>Other months</Text>
          {periods.filter((p) => p.id !== selected?.id).map((p) => (
            <Button key={p.id} variant="ghost" title={`${monthLabel(p.period_start)} · ${STATUS[p.status]}${p.status !== 'closed' && p.blocking_open ? ` · ${p.blocking_open} to fix` : ''}`}
              onPress={() => loadPeriod(p.id)} style={{ alignItems: 'flex-start' }} />
          ))}
        </Card>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  h: { fontFamily: fonts.display, fontSize: 20, color: colors.ink },
  h2: { fontFamily: fonts.bodyBold, fontSize: 15.5, color: colors.ink, marginBottom: 4 },
  p: { fontFamily: fonts.body, fontSize: 14, lineHeight: 21, color: colors.inkMuted },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 10 },
  row: { flexDirection: 'row', gap: 8, flexWrap: 'wrap' },
  stats: { flexDirection: 'row', flexWrap: 'wrap', gap: 18 },
  statLabel: { fontFamily: fonts.mono, fontSize: 9, letterSpacing: 1, textTransform: 'uppercase', color: colors.inkSub },
  statValue: { fontFamily: fonts.mono, fontSize: 15, color: colors.ink, marginTop: 4 },
  pill: { paddingVertical: 4, paddingHorizontal: 9, borderRadius: radii.sm, backgroundColor: colors.line },
  pillReview: { backgroundColor: colors.accentSoft },
  pillClosed: { backgroundColor: 'rgba(31,157,107,.12)' },
  pillText: { fontFamily: fonts.mono, fontSize: 10, letterSpacing: 0.8, textTransform: 'uppercase', color: colors.inkMuted },
  ringRow: { flexDirection: 'row', alignItems: 'center', gap: 18 },
  ringHead: { fontFamily: fonts.display, fontSize: 17, color: colors.ink, letterSpacing: -0.3 },
});
