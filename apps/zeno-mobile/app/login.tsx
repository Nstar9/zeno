import * as AppleAuthentication from 'expo-apple-authentication';
import { LinearGradient } from 'expo-linear-gradient';
import { Redirect, Stack } from 'expo-router';
import { useState } from 'react';
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import GoogleSignInButton from '@/components/GoogleSignInButton';
import ZenoLogo from '@/components/ZenoLogo';
import Button from '@/components/ui/Button';
import Input from '@/components/ui/Input';
import LoadingScreen from '@/components/ui/LoadingScreen';
import { colors, fonts, gradients, radii, spacing } from '@/constants/theme';
import { useAuth } from '@/lib/auth';
import { isAppleSignInAvailable, isGoogleAuthConfigured, signInWithApple } from '@/lib/oauth';

export default function LoginScreen() {
  // The hero sits at the very top of the window with no SafeAreaView above
  // it, so it has to clear the status bar itself.
  const insets = useSafeAreaInsets();
  const { user, loading, signIn, signUp, refreshUser } = useAuth();
  const googleConfigured = isGoogleAuthConfigured();

  const [mode, setMode] = useState<'signin' | 'signup'>('signin');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  if (!loading && user) {
    return <Redirect href="/(tabs)" />;
  }

  if (loading) {
    return <LoadingScreen />;
  }

  const extractError = (err: unknown) => {
    const e = err as { response?: { data?: { message?: string } }; message?: string };
    return e.response?.data?.message || e.message || 'Something went wrong.';
  };

  const onSubmit = async () => {
    setError('');
    if (!email.trim() || !password) {
      setError('Email and password are required.');
      return;
    }
    if (mode === 'signup' && password.length < 8) {
      setError('Password must be at least 8 characters.');
      return;
    }

    setSubmitting(true);
    try {
      if (mode === 'signin') {
        await signIn(email.trim().toLowerCase(), password);
      } else {
        await signUp(email.trim().toLowerCase(), password, fullName.trim() || undefined);
      }
    } catch (err) {
      setError(extractError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const onApple = async () => {
    setError('');
    setSubmitting(true);
    try {
      await signInWithApple();
      await refreshUser();
    } catch (err) {
      const msg = extractError(err);
      if (!msg.toLowerCase().includes('cancel')) setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <Stack.Screen options={{ headerShown: false }} />
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScrollView style={styles.scroll} contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
          <LinearGradient colors={gradients.hero} style={[styles.hero, { paddingTop: insets.top + spacing.x2 }]}>
            <ZenoLogo size="md" variant="dark" />
            <View style={styles.heroBadge}>
              <View style={styles.heroDot} />
              <Text style={styles.heroBadgeText}>The AI finance team</Text>
            </View>
            <Text style={styles.heroTitle}>Your books, closed every month.</Text>
            <Text style={styles.heroSub}>
              Zeno reads your receipts and bank feed, asks when something is missing, and a reviewer signs each month off.
            </Text>
          </LinearGradient>

          <View style={styles.formWrap}>
            <Text style={styles.formTitle}>{mode === 'signin' ? 'Sign in' : 'Create account'}</Text>
            <Text style={styles.formSub}>
              {mode === 'signin'
                ? 'Sign in to see your month.'
                : 'Scanning is free. Zeno Tax and Zeno Books when you want the rest.'}
            </Text>

            <View style={styles.card}>
              {mode === 'signup' && (
                <Input label="Full name" placeholder="Jane Doe" value={fullName} onChangeText={setFullName} autoCapitalize="words" />
              )}
              <Input
                label="Email"
                placeholder="you@email.com"
                value={email}
                onChangeText={setEmail}
                autoCapitalize="none"
                keyboardType="email-address"
                autoComplete="email"
              />
              <Input
                label="Password"
                placeholder={mode === 'signup' ? 'Min. 8 characters' : 'Your password'}
                value={password}
                onChangeText={setPassword}
                secureTextEntry
                autoComplete={mode === 'signin' ? 'password' : 'new-password'}
              />

              {error ? <Text style={styles.error}>{error}</Text> : null}

              <Button title={mode === 'signin' ? 'Sign in' : 'Create account'} onPress={onSubmit} loading={submitting} />

              {(googleConfigured || isAppleSignInAvailable()) && (
                <>
                  <View style={styles.dividerRow}>
                    <View style={styles.dividerLine} />
                    <Text style={styles.dividerText}>or continue with</Text>
                    <View style={styles.dividerLine} />
                  </View>

                  {googleConfigured ? (
                    <GoogleSignInButton
                      submitting={submitting}
                      onError={setError}
                      onSuccess={async () => {
                        setSubmitting(true);
                        try {
                          await refreshUser();
                        } finally {
                          setSubmitting(false);
                        }
                      }}
                    />
                  ) : null}

                  {isAppleSignInAvailable() && (
                    <AppleAuthentication.AppleAuthenticationButton
                      buttonType={AppleAuthentication.AppleAuthenticationButtonType.CONTINUE}
                      buttonStyle={AppleAuthentication.AppleAuthenticationButtonStyle.BLACK}
                      cornerRadius={radii.md}
                      style={styles.appleBtn}
                      onPress={onApple}
                    />
                  )}
                </>
              )}
            </View>

            <Pressable
              onPress={() => {
                setMode(mode === 'signin' ? 'signup' : 'signin');
                setError('');
              }}
              style={styles.switchRow}>
              <Text style={styles.switchText}>
                {mode === 'signin' ? "Don't have an account? " : 'Already have an account? '}
                <Text style={styles.switchLink}>{mode === 'signin' ? 'Sign up' : 'Sign in'}</Text>
              </Text>
            </Pressable>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </>
  );
}

const styles = StyleSheet.create({
  scroll: { flex: 1, backgroundColor: colors.bg },
  content: { flexGrow: 1 },
  hero: {
    paddingHorizontal: spacing.x2,
    paddingTop: spacing.x3,
    paddingBottom: spacing.x3,
    gap: 12,
  },
  heroBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'flex-start',
    gap: 8,
    marginTop: 8,
    backgroundColor: 'rgba(22,184,166,.12)',
    borderWidth: 1,
    borderColor: 'rgba(22,184,166,.26)',
    borderRadius: radii.pill,
    paddingHorizontal: 13,
    paddingVertical: 7,
  },
  heroDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: colors.mint,
  },
  heroBadgeText: {
    fontFamily: fonts.mono,
    fontSize: 11,
    letterSpacing: 1.2,
    textTransform: 'uppercase',
    color: colors.mint,
  },
  heroTitle: {
    fontFamily: fonts.displayExtra,
    fontSize: 32,
    lineHeight: 36,
    color: colors.panelText,
    letterSpacing: -0.8,
    maxWidth: 340,
  },
  heroSub: {
    fontFamily: fonts.body,
    fontSize: 16,
    lineHeight: 24,
    color: colors.panelMuted,
    maxWidth: 340,
  },
  formWrap: {
    flex: 1,
    padding: spacing.x2,
    marginTop: -12,
  },
  formTitle: {
    fontFamily: fonts.displayExtra,
    fontSize: 26,
    color: colors.ink,
    letterSpacing: -0.4,
  },
  formSub: {
    marginTop: 6,
    fontFamily: fonts.body,
    fontSize: 15,
    color: colors.inkMuted,
    marginBottom: 16,
  },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radii.xl,
    borderWidth: 1,
    borderColor: colors.line,
    padding: spacing.lg,
    gap: 14,
    ...Platform.select({
      ios: {
        shadowColor: '#07201E',
        shadowOffset: { width: 0, height: 10 },
        shadowOpacity: 0.06,
        shadowRadius: 24,
      },
      android: { elevation: 3 },
    }),
  },
  error: {
    fontFamily: fonts.body,
    fontSize: 13,
    color: colors.danger,
    backgroundColor: 'rgba(242,97,107,.08)',
    borderRadius: radii.sm,
    padding: 10,
  },
  dividerRow: { flexDirection: 'row', alignItems: 'center', gap: 10, marginVertical: 4 },
  dividerLine: { flex: 1, height: 1, backgroundColor: colors.line },
  dividerText: { fontFamily: fonts.body, fontSize: 12, color: colors.inkSub },
  appleBtn: { width: '100%', height: 50 },
  switchRow: { marginTop: 18, alignItems: 'center' },
  switchText: { fontFamily: fonts.body, fontSize: 14, color: colors.inkMuted },
  switchLink: { color: colors.accent, fontFamily: fonts.bodySemi },
});
