import axios from 'axios';
import {
  getToken,
  setToken,
  getRefreshToken,
  setRefreshToken,
  setUser,
  clearSession,
} from './auth';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:5001';
const baseURL = API_BASE_URL.endsWith('/api') ? API_BASE_URL : `${API_BASE_URL}/api`;

export async function refreshAccessToken() {
  const refreshToken = getRefreshToken();
  if (!refreshToken) return false;

  try {
    const res = await axios.post(
      `${baseURL}/auth/refresh`,
      {},
      { headers: { Authorization: `Bearer ${refreshToken}` } }
    );
    if (res.data?.access_token) {
      setToken(res.data.access_token);
      return true;
    }
  } catch {
    // Refresh token expired or invalid
  }
  return false;
}

export async function syncUserFromServer() {
  const token = getToken();
  if (!token) return null;

  const fetchMe = async () => {
    const res = await axios.get(`${baseURL}/auth/me`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    return res.data?.user || null;
  };

  try {
    let user = await fetchMe();
    if (user) {
      setUser(user);
      window.dispatchEvent(new CustomEvent('zeno:user-updated', { detail: user }));
      return user;
    }
  } catch (err) {
    if (err.response?.status === 401 && getRefreshToken()) {
      const ok = await refreshAccessToken();
      if (ok) {
        try {
          const res = await axios.get(`${baseURL}/auth/me`, {
            headers: { Authorization: `Bearer ${getToken()}` },
          });
          const user = res.data?.user;
          if (user) {
            setUser(user);
            window.dispatchEvent(new CustomEvent('zeno:user-updated', { detail: user }));
            return user;
          }
        } catch {
          // fall through
        }
      }
    }
  }
  return null;
}

/** Refresh tokens if needed and sync user profile from the API. */
export async function bootstrapSession() {
  if (!getToken() && getRefreshToken()) {
    const ok = await refreshAccessToken();
    if (!ok) {
      clearSession();
      return;
    }
  }
  if (getToken()) {
    let user = await syncUserFromServer();
    if (!user && getRefreshToken()) {
      const ok = await refreshAccessToken();
      if (ok) user = await syncUserFromServer();
    }
  }
}

/** Poll after Stripe checkout until the paid plan is active (webhook may lag). */
export async function confirmProUpgrade(maxAttempts = 6, delayMs = 2000) {
  for (let i = 0; i < maxAttempts; i += 1) {
    const user = await syncUserFromServer();
    if (user?.plan?.is_paid || user?.subscription_status === 'active') {
      return user;
    }
    if (i < maxAttempts - 1) {
      await new Promise((r) => setTimeout(r, delayMs));
    }
  }
  return syncUserFromServer();
}
