import * as Haptics from 'expo-haptics';
import * as ImagePicker from 'expo-image-picker';
import { LinearGradient } from 'expo-linear-gradient';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';

import Button from '@/components/ui/Button';
import { Card, Screen } from '@/components/ui/Screen';
import { MonoBadge, PageTitle } from '@/components/ui/StatCard';
import { colors, fonts, gradients, radii } from '@/constants/theme';
import { formatCurrency } from '@/lib/format';
import { zeno } from '@/lib/api';
import { useAuth } from '@/lib/auth';

export default function ScanScreen() {
  const router = useRouter();
  const { user } = useAuth();
  const [uploading, setUploading] = useState(false);
  const [lastResult, setLastResult] = useState<{ vendor: string; amount?: number; currency?: string; id?: string } | null>(null);

  const pickAndUpload = async (useCamera: boolean) => {
    const perm = useCamera
      ? await ImagePicker.requestCameraPermissionsAsync()
      : await ImagePicker.requestMediaLibraryPermissionsAsync();

    if (!perm.granted) {
      return;
    }

    const result = useCamera
      ? await ImagePicker.launchCameraAsync({ quality: 0.88, allowsEditing: false })
      : await ImagePicker.launchImageLibraryAsync({ quality: 0.88, mediaTypes: ['images'] });

    if (result.canceled || !result.assets?.[0]) return;

    const asset = result.assets[0];
    setUploading(true);
    setLastResult(null);

    try {
      const form = new FormData();
      form.append('file', {
        uri: asset.uri,
        name: asset.fileName || 'receipt.jpg',
        type: asset.mimeType || 'image/jpeg',
      } as unknown as Blob);

      const res = await zeno.receipts.upload(form);
      const receipt = res.data?.receipt || {};
      const vendor = receipt.vendor_name || 'Receipt';
      const amount = receipt.amount ?? res.data?.extracted_data?.amount;
      const currency = receipt.currency ?? res.data?.extracted_data?.currency;
      setLastResult({ vendor, amount, currency, id: receipt.id });
      await Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
    } catch (err: unknown) {
      await Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
      const message = (err as { response?: { data?: { message?: string } } })?.response?.data?.message;
      setLastResult({ vendor: message || 'Scan failed — try a clearer photo.' });
    } finally {
      setUploading(false);
    }
  };

  return (
    <Screen>
      <LinearGradient colors={gradients.hero} style={styles.hero}>
        <MonoBadge>AI receipt scan</MonoBadge>
        <PageTitle
          title="Scan a receipt"
          subtitle="Snap or upload — Zeno extracts vendor, amount, date, and category in seconds."
        />
      </LinearGradient>

      <Card style={styles.scanCard}>
        <View style={styles.scanVisual}>
          {uploading ? (
            <>
              <ActivityIndicator size="large" color={colors.accent} />
              <Text style={styles.scanningLabel}>Reading receipt…</Text>
            </>
          ) : (
            <>
              <Text style={styles.scanEmoji}>🧾</Text>
              <Text style={styles.scanHint}>Point at a receipt or upload from photos</Text>
            </>
          )}
        </View>

        <Button title="Take photo" onPress={() => pickAndUpload(true)} loading={uploading} />
        <Button title="Choose from library" variant="secondary" onPress={() => pickAndUpload(false)} disabled={uploading} />
      </Card>

      {lastResult && (
        <Card style={{ marginTop: 16 }}>
          <Text style={styles.resultLabel}>Last scan</Text>
          <Text style={styles.resultVendor}>{lastResult.vendor}</Text>
          {lastResult.amount != null && !Number.isNaN(Number(lastResult.amount)) && (
            <Text style={styles.resultAmount}>{formatCurrency(lastResult.amount, lastResult.currency || user?.plan?.currency)}</Text>
          )}
          {lastResult.id ? (
            <Button
              title="View expense"
              variant="ghost"
              style={{ marginTop: 12 }}
              onPress={() => router.push(`/expense/${lastResult.id}`)}
            />
          ) : null}
        </Card>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  hero: {
    marginHorizontal: -24,
    marginTop: -24,
    paddingHorizontal: 24,
    paddingTop: 8,
    paddingBottom: 20,
    marginBottom: 4,
  },
  scanCard: { gap: 12 },
  scanVisual: {
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.bg,
    borderRadius: radii.lg,
    borderWidth: 1,
    borderColor: colors.line,
    paddingVertical: 28,
    gap: 10,
    minHeight: 140,
  },
  scanEmoji: { fontSize: 40 },
  scanHint: {
    fontFamily: fonts.body,
    fontSize: 14,
    color: colors.inkMuted,
    textAlign: 'center',
    paddingHorizontal: 20,
  },
  scanningLabel: {
    fontFamily: fonts.bodySemi,
    fontSize: 14,
    color: colors.accent,
  },
  resultLabel: {
    fontFamily: fonts.mono,
    fontSize: 10,
    letterSpacing: 1,
    textTransform: 'uppercase',
    color: colors.inkSub,
  },
  resultVendor: {
    marginTop: 6,
    fontFamily: fonts.bodySemi,
    fontSize: 18,
    color: colors.ink,
  },
  resultAmount: {
    marginTop: 4,
    fontFamily: fonts.displayExtra,
    fontSize: 24,
    color: colors.accent,
  },
});
