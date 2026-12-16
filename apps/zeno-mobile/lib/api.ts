import { createZenoClient } from '@zeno/api-client';
import Constants from 'expo-constants';

import * as storage from './storage';

const extra = Constants.expoConfig?.extra ?? {};
// EXPO_PUBLIC_API_URL is inlined at bundle time, so setting it is a deliberate
// choice to point a dev build at a local API; app.json carries production.
const API_URL = process.env.EXPO_PUBLIC_API_URL || (extra.apiUrl as string) || 'http://localhost:5001';

export const zeno = createZenoClient({
  baseURL: API_URL,
  getAccessToken: () => storage.getAccessToken(),
  getRefreshToken: () => storage.getRefreshToken(),
  setAccessToken: (token: string) => storage.setAccessToken(token),
  clearSession: () => storage.clearSession(),
  onUnauthorized: () => {},
  getBusinessId: () => storage.getBusinessId(),
});

export { API_URL };
