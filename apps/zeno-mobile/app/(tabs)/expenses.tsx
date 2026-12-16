import { useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { FlatList, Pressable, RefreshControl, StyleSheet, Text, View } from 'react-native';
import { useFocusEffect } from 'expo-router';

import EmptyState from '@/components/ui/EmptyState';
import { PageTitle } from '@/components/ui/StatCard';
import { CategoryPill } from '@/components/ui/StatCard';
import { colors, fonts } from '@/constants/theme';
import { formatCurrency, formatShortDate } from '@/lib/format';
import { zeno } from '@/lib/api';
import { useAuth } from '@/lib/auth';

type Receipt = {
  id: string;
  vendor_name?: string;
  amount?: number;
  transaction_date?: string;
  category?: string;
  currency?: string;
  confidence_score?: number;
};

export default function ExpensesScreen() {
  const router = useRouter();
  const { user } = useAuth();
  const [items, setItems] = useState<Receipt[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await zeno.receipts.list({ limit: 100 });
      setItems(res.data.receipts || []);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load])
  );

  return (
    <View style={styles.wrap}>
      <View style={styles.headerPad}>
        <PageTitle title="Expenses" subtitle="Recent receipts and manual entries." />
      </View>

      <FlatList
        data={items}
        keyExtractor={(item) => item.id}
        refreshControl={<RefreshControl refreshing={loading} onRefresh={load} tintColor={colors.accent} />}
        contentContainerStyle={styles.list}
        ListEmptyComponent={
          !loading ? (
            <EmptyState
              title="No expenses yet"
              subtitle="Scan your first receipt from the Scan tab — Zeno will extract the details automatically."
              actionLabel="Scan a receipt"
              onAction={() => router.push('/(tabs)')}
            />
          ) : null
        }
        renderItem={({ item }) => (
          <Pressable
            onPress={() => router.push(`/expense/${item.id}`)}
            style={({ pressed }) => [styles.row, pressed && { opacity: 0.85 }]}>
            <View style={styles.rowMain}>
              <Text style={styles.vendor}>{item.vendor_name || 'Unknown vendor'}</Text>
              <View style={styles.metaRow}>
                <CategoryPill category={item.category} />
                {item.transaction_date ? (
                  <Text style={styles.date}>{formatShortDate(item.transaction_date)}</Text>
                ) : null}
              </View>
            </View>
            <Text style={styles.amount}>{formatCurrency(item.amount, item.currency || user?.plan?.currency)}</Text>
          </Pressable>
        )}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { flex: 1, backgroundColor: colors.bg },
  headerPad: { paddingHorizontal: 24, paddingTop: 8 },
  list: { paddingHorizontal: 24, paddingBottom: 40, gap: 10 },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: colors.line,
    padding: 16,
    gap: 12,
  },
  rowMain: { flex: 1, gap: 8 },
  vendor: { fontFamily: fonts.bodySemi, fontSize: 16, color: colors.ink },
  metaRow: { flexDirection: 'row', alignItems: 'center', gap: 8, flexWrap: 'wrap' },
  date: { fontFamily: fonts.body, fontSize: 12, color: colors.inkSub },
  amount: { fontFamily: fonts.bodyBold, fontSize: 16, color: colors.ink },
});
