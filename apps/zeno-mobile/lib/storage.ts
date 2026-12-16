import * as SecureStore from 'expo-secure-store';

const KEYS = {
  access: 'zeno_access_token',
  refresh: 'zeno_refresh_token',
  business: 'zeno_business',
} as const;

export async function getAccessToken() {
  return SecureStore.getItemAsync(KEYS.access);
}

export async function getRefreshToken() {
  return SecureStore.getItemAsync(KEYS.refresh);
}

export async function setTokens(access: string, refresh?: string) {
  await SecureStore.setItemAsync(KEYS.access, access);
  if (refresh) {
    await SecureStore.setItemAsync(KEYS.refresh, refresh);
  }
}

export async function setAccessToken(access: string) {
  await SecureStore.setItemAsync(KEYS.access, access);
}

export async function clearSession() {
  await SecureStore.deleteItemAsync(KEYS.access);
  await SecureStore.deleteItemAsync(KEYS.refresh);
  await SecureStore.deleteItemAsync(KEYS.business);
}

/** Whose books the app is acting in; null means the person's own. */
export async function getBusinessId() {
  return SecureStore.getItemAsync(KEYS.business);
}

export async function setBusinessId(businessId: string | null) {
  if (businessId) await SecureStore.setItemAsync(KEYS.business, businessId);
  else await SecureStore.deleteItemAsync(KEYS.business);
}
