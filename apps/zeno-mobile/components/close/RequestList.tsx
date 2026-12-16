import * as Haptics from 'expo-haptics';
import * as ImagePicker from 'expo-image-picker';
import { useState } from 'react';
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import Button from '@/components/ui/Button';
import { colors, fonts, radii } from '@/constants/theme';
import { formatCurrency, formatDate } from '@/lib/format';

/**
 * What Zeno needs from the customer to close the month, one item at a time.
 *
 * The same questions as the web and the no-sign-in link, built for a thumb:
 * the likely answer is already selected, a receipt goes straight from the
 * camera, and every item can be explained instead -- "I do not have it" is a
 * real answer the reviewer needs to hear.
 */

export type Choice = { value: string; label: string };
export type RequestItem = {
  id: string;
  kind: string;
  type: 'evidence' | 'category' | 'flow' | 'confirm' | 'fields' | 'invoice' | null;
  status: 'open' | 'answered' | 'settled';
  blocking: boolean;
  question: string;
  vendor?: string | null;
  amount?: number | null;
  amount_text?: string | null;
  receipt_amount_text?: string | null;
  currency?: string;
  date?: string | null;
  fields: string[];
  choices: Choice[];
  proposal?: { value: string; reason?: string | null } | null;
  response?: { action?: string; value?: string; note?: string; receipt_added?: boolean } | null;
};

type Props = {
  items: RequestItem[];
  onAnswer: (itemId: string, body: Record<string, unknown>) => Promise<void>;
  onUpload: (itemId: string, file: { uri: string; name: string; type: string }) => Promise<void>;
};

const MIN_NOTE = 8;
const FIELD_LABELS: Record<string, string> = { vendor: 'Vendor', amount: 'Amount', date: 'Date (YYYY-MM-DD)' };

function answeredText(item: RequestItem) {
  if (item.status === 'settled') return 'Sorted.';
  const r = item.response || {};
  if (r.receipt_added) return 'Receipt added. Zeno is reading it.';
  if (r.action === 'explain') return `Sent to your reviewer: “${r.note}”`;
  if (r.action === 'category') return `Filed as ${r.value}.`;
  if (r.action === 'flow' || r.action === 'invoice') return `Saved: ${item.choices.find((c) => c.value === r.value)?.label || r.value}.`;
  if (r.action === 'confirm') return 'Confirmed.';
  if (r.action === 'fields') return 'Details saved.';
  return 'Answered.';
}

function Item({ item, onAnswer, onUpload }: { item: RequestItem } & Omit<Props, 'items'>) {
  const initialMode = item.type === 'fields' ? 'fields' : 'main';
  const [mode, setMode] = useState<'main' | 'explain' | 'fields'>(initialMode);
  const [value, setValue] = useState(item.proposal?.value || '');
  const [note, setNote] = useState('');
  const [values, setValues] = useState<Record<string, string>>({
    vendor: item.vendor || '',
    amount: item.amount != null ? String(item.amount) : '',
    date: item.date || '',
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError('');
    try {
      await fn();
      await Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
    } catch (err) {
      const message = (err as { response?: { data?: { message?: string } } })?.response?.data?.message;
      setError(message || 'That did not go through. Please try again.');
      await Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
    } finally {
      setBusy(false);
    }
  };

  const pickReceipt = async (camera: boolean) => {
    const perm = camera
      ? await ImagePicker.requestCameraPermissionsAsync()
      : await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!perm.granted) return;
    const result = camera
      ? await ImagePicker.launchCameraAsync({ quality: 0.88 })
      : await ImagePicker.launchImageLibraryAsync({ quality: 0.88, mediaTypes: ['images'] });
    if (result.canceled || !result.assets?.[0]) return;
    const asset = result.assets[0];
    await run(() => onUpload(item.id, {
      uri: asset.uri,
      name: asset.fileName || 'receipt.jpg',
      type: asset.mimeType || 'image/jpeg',
    }));
  };

  const saveFields = () => {
    const shown = item.fields?.length ? item.fields : ['vendor', 'amount', 'date'];
    const body: Record<string, string> = {};
    shown.forEach((f) => {
      const v = (values[f] || '').trim();
      if (!v) return;
      if (item.type === 'confirm') {
        const original = f === 'amount' ? (item.amount != null ? String(item.amount) : '') : (item[f as 'vendor' | 'date'] || '');
        if (v !== original) body[f] = v;
      } else {
        body[f] = v;
      }
    });
    if (!Object.keys(body).length) {
      setError(item.type === 'confirm' ? 'Change a detail, or go back and confirm it is right.' : 'Fill this in to continue.');
      return;
    }
    run(() => onAnswer(item.id, { action: 'fields', values: body }));
  };

  const open = item.status === 'open';
  const shownFields = item.fields?.length ? item.fields : ['vendor', 'amount', 'date'];
  const proposalLabel = item.proposal
    ? item.choices.find((c) => c.value === item.proposal?.value)?.label || item.proposal.value
    : null;

  return (
    <View style={[styles.item, item.status === 'settled' && { opacity: 0.6 }]}>
      <View style={styles.head}>
        <Text style={styles.vendor} numberOfLines={2}>{item.vendor || 'Untitled'}</Text>
        <Text style={styles.amount}>{item.amount_text || (item.amount != null ? formatCurrency(item.amount, item.currency) : '—')}</Text>
      </View>
      <Text style={styles.meta}>
        {item.date ? formatDate(item.date) : 'No date'}{item.blocking && open ? ' · needed to close the month' : ''}
      </Text>
      <Text style={styles.question}>{item.question}</Text>
      {item.kind === 'evidence_mismatch' && item.receipt_amount_text ? (
        <Text style={styles.meta}>The receipt says {item.receipt_amount_text}; the charge was {item.amount_text}.</Text>
      ) : null}

      {!open ? (
        <Text style={[styles.answered, item.status === 'settled' && { color: colors.inkMuted }]}>{answeredText(item)}</Text>
      ) : mode === 'explain' ? (
        <View style={styles.block}>
          <TextInput
            value={note}
            onChangeText={setNote}
            multiline
            maxLength={500}
            autoFocus
            placeholder={item.type === 'evidence' ? 'What was it for? e.g. "Parking at a client site, paid cash."' : 'Tell your reviewer what this is.'}
            placeholderTextColor={colors.inkSub}
            style={styles.textarea}
          />
          <View style={styles.row}>
            <Button title={busy ? 'Sending…' : 'Send to my reviewer'} disabled={busy || note.trim().length < MIN_NOTE}
              onPress={() => run(() => onAnswer(item.id, { action: 'explain', note: note.trim() }))} style={styles.grow} />
            <Button title="Back" variant="ghost" onPress={() => { setMode(initialMode); setError(''); }} />
          </View>
        </View>
      ) : mode === 'fields' ? (
        <View style={styles.block}>
          {shownFields.map((f) => (
            <View key={f} style={{ gap: 4 }}>
              <Text style={styles.label}>{FIELD_LABELS[f]}</Text>
              <TextInput
                value={values[f]}
                onChangeText={(t) => setValues((v) => ({ ...v, [f]: t }))}
                keyboardType={f === 'amount' ? 'decimal-pad' : f === 'date' ? 'numbers-and-punctuation' : 'default'}
                placeholder={f === 'amount' ? '0.00' : f === 'date' ? '2026-08-14' : ''}
                placeholderTextColor={colors.inkSub}
                style={styles.input}
              />
            </View>
          ))}
          <View style={styles.row}>
            <Button title={busy ? 'Saving…' : 'Save'} disabled={busy} onPress={saveFields} style={styles.grow} />
            {item.type === 'confirm' ? (
              <Button title="Back" variant="ghost" onPress={() => { setMode('main'); setError(''); }} />
            ) : (
              <Button title="Explain instead" variant="ghost" onPress={() => { setMode('explain'); setError(''); }} />
            )}
          </View>
        </View>
      ) : item.type === 'evidence' ? (
        <View style={styles.row}>
          <Button title={busy ? 'Uploading…' : 'Take a photo'} disabled={busy} onPress={() => pickReceipt(true)} style={styles.grow} />
          <Button title="Photo library" variant="secondary" disabled={busy} onPress={() => pickReceipt(false)} />
          <Button title="I don't have it" variant="ghost" onPress={() => setMode('explain')} />
        </View>
      ) : item.type === 'confirm' ? (
        <View style={styles.row}>
          <Button title="Yes, it's right" disabled={busy} onPress={() => run(() => onAnswer(item.id, { action: 'confirm' }))} style={styles.grow} />
          <Button title="No, fix it" variant="secondary" onPress={() => setMode('fields')} />
        </View>
      ) : (
        <View style={styles.block}>
          {item.proposal ? (
            <Text style={styles.meta}>
              Zeno suggests <Text style={{ color: colors.ink, fontFamily: fonts.bodySemi }}>{proposalLabel}</Text>
              {item.proposal.reason ? ` — ${item.proposal.reason}` : '.'}
            </Text>
          ) : null}
          <View style={[styles.choices, (item.type === 'flow' || item.type === 'invoice') && { flexDirection: 'column' }]}>
            {item.choices.map((c) => {
              const on = value === c.value;
              return (
                <Pressable key={c.value} onPress={() => setValue(c.value)} accessibilityRole="radio" accessibilityState={{ selected: on }}
                  style={[styles.choice, on && styles.choiceOn]}>
                  <Text style={[styles.choiceText, on && { color: colors.accent }]}>{c.label}</Text>
                </Pressable>
              );
            })}
          </View>
          <View style={styles.row}>
            <Button title={busy ? 'Saving…' : 'Save'} disabled={busy || !value}
              onPress={() => run(() => onAnswer(item.id, { action: item.type, value }))} style={styles.grow} />
            <Button title="Not sure? Explain" variant="ghost" onPress={() => setMode('explain')} />
          </View>
        </View>
      )}

      {error ? <Text style={styles.error} accessibilityRole="alert">{error}</Text> : null}
    </View>
  );
}

export default function RequestList({ items, onAnswer, onUpload }: Props) {
  const [showSettled, setShowSettled] = useState(false);
  const active = items.filter((i) => i.status !== 'settled');
  const settled = items.filter((i) => i.status === 'settled');
  return (
    <View>
      {active.map((item) => <Item key={`${item.id}-${item.status}`} item={item} onAnswer={onAnswer} onUpload={onUpload} />)}
      {settled.length > 0 ? (
        <>
          <Pressable onPress={() => setShowSettled((v) => !v)} style={styles.toggle}>
            <Text style={styles.toggleText}>{showSettled ? 'Hide' : 'Show'} {settled.length} sorted item{settled.length === 1 ? '' : 's'}</Text>
          </Pressable>
          {showSettled ? settled.map((item) => <Item key={`${item.id}-${item.status}`} item={item} onAnswer={onAnswer} onUpload={onUpload} />) : null}
        </>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  item: { paddingVertical: 16, borderBottomWidth: 1, borderBottomColor: colors.line, gap: 6 },
  head: { flexDirection: 'row', justifyContent: 'space-between', gap: 12, alignItems: 'flex-start' },
  vendor: { flex: 1, fontFamily: fonts.bodySemi, fontSize: 15.5, color: colors.ink },
  amount: { fontFamily: fonts.mono, fontSize: 14, color: colors.ink },
  meta: { fontFamily: fonts.body, fontSize: 13, color: colors.inkMuted, lineHeight: 19 },
  question: { fontFamily: fonts.bodyMedium, fontSize: 15, color: colors.ink, lineHeight: 21, marginTop: 4 },
  answered: { fontFamily: fonts.body, fontSize: 14, color: colors.accent, marginTop: 4, lineHeight: 20 },
  block: { gap: 10, marginTop: 6 },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6, alignItems: 'center' },
  grow: { flexGrow: 1 },
  choices: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  choice: { paddingVertical: 10, paddingHorizontal: 14, borderRadius: radii.md, borderWidth: 1, borderColor: colors.lineStrong, backgroundColor: colors.surface },
  choiceOn: { borderColor: colors.accentBorder, backgroundColor: colors.accentSoft },
  choiceText: { fontFamily: fonts.bodySemi, fontSize: 14, color: colors.ink },
  textarea: { minHeight: 90, textAlignVertical: 'top', backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.lineStrong, borderRadius: radii.md, padding: 12, fontFamily: fonts.body, fontSize: 15, color: colors.ink },
  input: { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.lineStrong, borderRadius: radii.md, paddingHorizontal: 12, paddingVertical: 11, fontFamily: fonts.body, fontSize: 15, color: colors.ink },
  label: { fontFamily: fonts.bodySemi, fontSize: 12.5, color: colors.inkMuted },
  error: { fontFamily: fonts.body, fontSize: 13, color: colors.danger, marginTop: 4 },
  toggle: { paddingVertical: 14 },
  toggleText: { fontFamily: fonts.bodySemi, fontSize: 14, color: colors.inkMuted },
});
