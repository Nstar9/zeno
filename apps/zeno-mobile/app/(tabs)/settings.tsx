import { Image } from 'expo-image';
import * as Linking from 'expo-linking';
import { useEffect, useState } from 'react';
import { Alert, Pressable, StyleSheet, Text, View } from 'react-native';

import ZenoLogo from '@/components/ZenoLogo';
import Button from '@/components/ui/Button';
import { Card, Screen } from '@/components/ui/Screen';
import { PageTitle } from '@/components/ui/StatCard';
import { colors, fonts } from '@/constants/theme';
import { useAuth } from '@/lib/auth';
import * as storage from '@/lib/storage';

const WEB_URL = 'https://zeno.example.com';

export default function SettingsScreen() {
  const { user, isPro, signOut } = useAuth();
  const [acting, setActing] = useState<string | null>(null);
  useEffect(() => { storage.getBusinessId().then(setActing); }, []);
  const memberships = user?.memberships || [];
  const actingIn = memberships.find((m) => m.business_id === acting) || null;
  const switchTo = async (businessId: string | null) => {
    await storage.setBusinessId(businessId);
    setActing(businessId);
  };

  const confirmSignOut = () => {
    Alert.alert('Sign out', 'Are you sure you want to sign out?', [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Sign out', style: 'destructive', onPress: signOut },
    ]);
  };

  return (
    <Screen>
      <PageTitle title="Settings" subtitle="Account, plan, and preferences." />

      <Card style={styles.profileCard}>
        <View style={styles.profileRow}>
          {user?.avatar_url ? (
            <Image source={{ uri: user.avatar_url }} style={styles.avatar} />
          ) : (
            <View style={styles.avatarFallback}>
              <Text style={styles.avatarLetter}>{(user?.email?.[0] || 'Z').toUpperCase()}</Text>
            </View>
          )}
          <View style={{ flex: 1 }}>
            <Text style={styles.name}>{user?.full_name || 'Zeno user'}</Text>
            <Text style={styles.email}>{user?.email}</Text>
            <View style={[styles.planBadge, isPro && styles.planBadgePro]}>
              <Text style={[styles.planText, isPro && styles.planTextPro]}>
                {user?.plan?.tier_name || (isPro ? 'Zeno Tax' : 'Free plan')}{user?.plan?.is_pilot ? ' · pilot' : ''}
              </Text>
            </View>
            {user?.plan?.plan_note || user?.plan?.legacy_note ? (
              <Text style={styles.email}>{user.plan.plan_note || user.plan.legacy_note}</Text>
            ) : null}
          </View>
        </View>
      </Card>

      {!isPro && (
        <Card style={{ marginTop: 12, gap: 10 }}>
          <Text style={styles.sectionTitle}>Zeno Tax</Text>
          <Text style={styles.sectionSub}>
            Deductions, what to set aside for each deadline, bank sync and a link for your accountant
            {user?.plan?.currency_symbol && user?.plan?.price_monthly ? ` — ${user.plan.currency_symbol}${user.plan.price_monthly}/mo.` : '.'}
          </Text>
          <Button title="See plans on zeno.example.com" onPress={() => Linking.openURL(`${WEB_URL}/pricing`)} />
        </Card>
      )}

      {memberships.length > 0 ? (
        <Card style={{ marginTop: 12, gap: 10 }}>
          <Text style={styles.sectionTitle}>Acting in</Text>
          <Text style={styles.sectionSub}>
            {actingIn ? `You are ${actingIn.role === 'accountant' ? 'the accountant' : 'staff'} in ${actingIn.business}'s books.` : 'Your own books. Switch to a business you were invited into.'}
          </Text>
          {[{ business_id: null as string | null, business: 'My own books', role: '' }, ...memberships].map((m) => {
            const on = (m.business_id || null) === (acting || null);
            return (
              <Pressable key={m.business_id || 'own'} onPress={() => switchTo(m.business_id)} accessibilityRole="radio" accessibilityState={{ selected: on }}
                style={[styles.choice, on && styles.choiceOn]}>
                <Text style={[styles.choiceText, on && { color: colors.accent }]}>{m.business}{m.role ? ` · ${m.role}` : ''}</Text>
              </Pressable>
            );
          })}
        </Card>
      ) : null}

      <Card style={{ marginTop: 12, gap: 10 }}>
        <Text style={styles.sectionTitle}>Your business</Text>
        <Text style={styles.sectionSub}>Where it is registered, what it does, and whether Zeno Books fits. Answer or change this on the web.</Text>
        <Button title="Open on zeno.example.com" variant="secondary" onPress={() => Linking.openURL(`${WEB_URL}/settings`)} />
      </Card>

      <Card style={{ marginTop: 12, gap: 10 }}>
        <Text style={styles.sectionTitle}>Help & legal</Text>
        <Button title="Help center" variant="secondary" onPress={() => Linking.openURL(`${WEB_URL}/help`)} />
        <Button title="Privacy policy" variant="secondary" onPress={() => Linking.openURL(`${WEB_URL}/privacy`)} />
      </Card>

      <View style={styles.footer}>
        <ZenoLogo size="sm" showWordmark />
        <Text style={styles.version}>Zeno Mobile · zeno.example.com</Text>
      </View>

      <Button title="Sign out" variant="danger" onPress={confirmSignOut} style={{ marginTop: 20 }} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  profileCard: { padding: 18 },
  profileRow: { flexDirection: 'row', alignItems: 'center', gap: 14 },
  avatar: { width: 52, height: 52, borderRadius: 14 },
  avatarFallback: {
    width: 52,
    height: 52,
    borderRadius: 14,
    backgroundColor: colors.accentSoft,
    borderWidth: 1,
    borderColor: colors.accentBorder,
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatarLetter: { fontFamily: fonts.bodyBold, fontSize: 20, color: colors.accent },
  name: { fontFamily: fonts.bodySemi, fontSize: 17, color: colors.ink },
  email: { marginTop: 2, fontFamily: fonts.body, fontSize: 13, color: colors.inkMuted },
  planBadge: {
    alignSelf: 'flex-start',
    marginTop: 8,
    backgroundColor: colors.bg,
    borderRadius: 999,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderWidth: 1,
    borderColor: colors.line,
  },
  planBadgePro: { backgroundColor: colors.accentSoft, borderColor: colors.accentBorder },
  planText: { fontFamily: fonts.bodySemi, fontSize: 12, color: colors.inkMuted },
  planTextPro: { color: colors.accent },
  sectionTitle: { fontFamily: fonts.bodySemi, fontSize: 15, color: colors.ink },
  sectionSub: { fontFamily: fonts.body, fontSize: 13, lineHeight: 20, color: colors.inkMuted },
  choice: { paddingVertical: 10, paddingHorizontal: 12, borderRadius: 10, borderWidth: 1, borderColor: colors.line, backgroundColor: colors.surface },
  choiceOn: { borderColor: colors.accentBorder, backgroundColor: colors.accentSoft },
  choiceText: { fontFamily: fonts.bodySemi, fontSize: 14, color: colors.ink },
  footer: { marginTop: 28, alignItems: 'center', gap: 8 },
  version: { fontFamily: fonts.body, fontSize: 12, color: colors.inkSub },
});
