import { Image } from 'expo-image';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Alert, StyleSheet, Text, View } from 'react-native';

import Button from '@/components/ui/Button';
import { Card, Screen } from '@/components/ui/Screen';
import { CategoryPill } from '@/components/ui/StatCard';
import { colors, fonts } from '@/constants/theme';
import { formatCurrency, formatDate } from '@/lib/format';
import { zeno } from '@/lib/api';
import { useAuth } from '@/lib/auth';

type Receipt = {
  id: string;
  vendor_name?: string;
  amount?: number;
  transaction_date?: string;
  category?: string;
  notes?: string;
  image_url?: string;
  currency?: string;
  confidence_score?: number;
};

export default function ExpenseDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [loading, setLoading] = useState(true);
  const [deleting, setDeleting] = useState(false);

  const load = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    try {
      const res = await zeno.receipts.get(id);
      setReceipt(res.data.receipt || res.data);
    } catch {
      setReceipt(null);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const onDelete = () => {
    Alert.alert('Delete expense', 'This cannot be undone.', [
      { text: 'Cancel', style: 'cancel' },
      {
        text: 'Delete',
        style: 'destructive',
        onPress: async () => {
          if (!id) return;
          setDeleting(true);
          try {
            await zeno.receipts.delete(id);
            router.back();
          } catch {
            Alert.alert('Error', 'Could not delete this expense.');
          } finally {
            setDeleting(false);
          }
        },
      },
    ]);
  };

  if (loading) {
    return (
      <View style={styles.center}>
        <ActivityIndicator color={colors.accent} size="large" />
      </View>
    );
  }

  if (!receipt) {
    return (
      <Screen>
        <Text style={styles.error}>Expense not found.</Text>
        <Button title="Go back" variant="secondary" onPress={() => router.back()} />
      </Screen>
    );
  }

  return (
    <Screen>
      {receipt.image_url ? (
        <Image source={{ uri: receipt.image_url }} style={styles.image} contentFit="cover" />
      ) : null}

      <Card style={{ marginTop: 16 }}>
        <Text style={styles.vendor}>{receipt.vendor_name || 'Unknown vendor'}</Text>
        <Text style={styles.amount}>{formatCurrency(receipt.amount, receipt.currency || user?.plan?.currency)}</Text>
        <View style={styles.metaRow}>
          <CategoryPill category={receipt.category} />
        </View>
        <Text style={styles.metaLine}>Date · {formatDate(receipt.transaction_date)}</Text>
        {receipt.confidence_score != null && (
          <Text style={styles.metaLine}>AI confidence · {receipt.confidence_score}%</Text>
        )}
        {receipt.notes ? <Text style={styles.notes}>{receipt.notes}</Text> : null}
      </Card>

      <Button title="Delete expense" variant="danger" loading={deleting} onPress={onDelete} style={{ marginTop: 20 }} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.bg },
  image: { width: '100%', height: 220, borderRadius: 16, backgroundColor: colors.line },
  vendor: { fontFamily: fonts.displayExtra, fontSize: 24, color: colors.ink },
  amount: { marginTop: 6, fontFamily: fonts.displayExtra, fontSize: 32, color: colors.accent },
  metaRow: { marginTop: 12 },
  metaLine: { marginTop: 10, fontFamily: fonts.body, fontSize: 14, color: colors.inkMuted },
  notes: { marginTop: 12, fontFamily: fonts.body, fontSize: 14, lineHeight: 21, color: colors.inkBody },
  error: { fontFamily: fonts.bodySemi, fontSize: 16, color: colors.danger, marginBottom: 16 },
});
