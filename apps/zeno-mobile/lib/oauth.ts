import * as AppleAuthentication from 'expo-apple-authentication';
import * as Google from 'expo-auth-session/providers/google';
import * as WebBrowser from 'expo-web-browser';
import Constants from 'expo-constants';
import { Platform } from 'react-native';

import { zeno } from '@/lib/api';
import * as storage from '@/lib/storage';

WebBrowser.maybeCompleteAuthSession();

const extra = Constants.expoConfig?.extra ?? {};

function googleConfig() {
  const webClientId =
    (process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID ||
      (extra.googleWebClientId as string) ||
      '').trim() || undefined;
  const iosClientId =
    (process.env.EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID ||
      (extra.googleIosClientId as string) ||
      '').trim() || undefined;
  const androidClientId =
    (process.env.EXPO_PUBLIC_GOOGLE_ANDROID_CLIENT_ID ||
      (extra.googleAndroidClientId as string) ||
      '').trim() || undefined;

  return { webClientId, iosClientId, androidClientId };
}

/** True when this platform has the client ID Expo requires for Google Sign-In. */
export function isGoogleAuthConfigured() {
  const { webClientId, iosClientId, androidClientId } = googleConfig();
  if (Platform.OS === 'ios') return Boolean(iosClientId);
  if (Platform.OS === 'android') return Boolean(androidClientId);
  return Boolean(webClientId);
}

/**
 * Only call this hook when `isGoogleAuthConfigured()` is true
 * (e.g. inside a child component that mounts conditionally).
 */
export function useGoogleAuth() {
  const { webClientId, iosClientId, androidClientId } = googleConfig();

  // Expo requires a platform client id. Fall back to web client for Expo Go / local dev.
  const [request, , promptAsync] = Google.useIdTokenAuthRequest({
    webClientId,
    iosClientId: iosClientId || webClientId,
    androidClientId: androidClientId || webClientId,
  });

  const signInWithGoogle = async () => {
    if (!isGoogleAuthConfigured()) {
      throw new Error(
        'Google Sign-In is not configured yet. Use email/password, or add EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID to apps/zeno-mobile/.env'
      );
    }
    const result = await promptAsync();
    if (result.type !== 'success') {
      throw new Error('Google Sign-In was cancelled.');
    }
    const idToken = result.params?.id_token || result.authentication?.idToken;
    if (!idToken) {
      throw new Error('Google did not return a sign-in token.');
    }
    const res = await zeno.auth.googleMobile(idToken);
    await storage.setTokens(res.data.access_token, res.data.refresh_token);
    return res.data.user;
  };

  return { signInWithGoogle, googleReady: !!request };
}

export async function signInWithApple() {
  if (Platform.OS !== 'ios') {
    throw new Error('Apple Sign-In is only available on iOS.');
  }

  const credential = await AppleAuthentication.signInAsync({
    requestedScopes: [
      AppleAuthentication.AppleAuthenticationScope.FULL_NAME,
      AppleAuthentication.AppleAuthenticationScope.EMAIL,
    ],
  });

  if (!credential.identityToken) {
    throw new Error('Apple Sign-In failed — no identity token.');
  }

  const fullName = [
    credential.fullName?.givenName,
    credential.fullName?.familyName,
  ]
    .filter(Boolean)
    .join(' ');

  const res = await zeno.auth.appleSignIn(
    credential.identityToken,
    fullName || undefined
  );
  await storage.setTokens(res.data.access_token, res.data.refresh_token);
  return res.data.user;
}

function isExpoGo() {
  return Constants.appOwnership === 'expo' || Constants.executionEnvironment === 'storeClient';
}

export function isAppleSignInAvailable() {
  // Native Apple button is not implemented in Expo Go (TestFlight/dev build only).
  if (Platform.OS !== 'ios' || isExpoGo()) return false;
  return true;
}
