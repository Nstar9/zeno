import axios from 'axios';

/**
 * Create a Zeno API client for web or React Native.
 * Pass storage adapters instead of using localStorage directly.
 */
export function createZenoClient({
  baseURL,
  getAccessToken,
  getRefreshToken,
  setAccessToken,
  clearSession,
  onUnauthorized,
  getBusinessId,
}) {
  const apiBase = baseURL.endsWith('/api') ? baseURL : `${baseURL.replace(/\/$/, '')}/api`;

  const api = axios.create({
    baseURL: apiBase,
    headers: { 'Content-Type': 'application/json' },
    withCredentials: true,
    timeout: 15000,
  });

  api.interceptors.request.use(async (config) => {
    const token = await Promise.resolve(getAccessToken?.());
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    // Whose books this request is in; absent means the person's own.
    const business = await Promise.resolve(getBusinessId?.());
    if (business) {
      config.headers['X-Business'] = business;
    }
    if (config.data instanceof FormData) {
      delete config.headers['Content-Type'];
    }
    return config;
  });

  api.interceptors.response.use(
    (response) => response,
    async (error) => {
      const original = error.config;
      if (error.response?.status === 401 && original && !original._retry) {
        original._retry = true;
        const refreshToken = await Promise.resolve(getRefreshToken?.());
        if (refreshToken) {
          try {
            const res = await axios.post(
              `${apiBase}/auth/refresh`,
              {},
              { headers: { Authorization: `Bearer ${refreshToken}` } }
            );
            const newToken = res.data.access_token;
            setAccessToken?.(newToken);
            original.headers.Authorization = `Bearer ${newToken}`;
            return api(original);
          } catch {
            // fall through
          }
        }
        await Promise.resolve(clearSession?.());
        onUnauthorized?.();
      }
      return Promise.reject(error);
    }
  );

  return {
    api,
    auth: {
      login: (email, password) => api.post('/auth/login', { email, password }),
      register: (payload) => api.post('/auth/signup', payload),
      me: () => api.get('/auth/me'),
      googleUrl: () => api.get('/auth/google/url'),
      googleMobile: (idToken) => api.post('/auth/google/mobile', { id_token: idToken }),
      appleSignIn: (identityToken, fullName) =>
        api.post('/auth/apple/callback', {
          identity_token: identityToken,
          ...(fullName ? { full_name: fullName } : {}),
        }),
      appleUrl: () => api.get('/auth/apple/url'),
    },
    receipts: {
      list: (params) => api.get('/receipts/', { params }),
      upload: (formData) => api.post('/receipts/upload', formData),
      get: (id) => api.get(`/receipts/${id}`),
      delete: (id) => api.delete(`/receipts/${id}`),
    },
    billing: {
      status: () => api.get('/billing/status'),
      checkout: () => api.post('/billing/checkout'),
    },
    account: {
      plan: () => api.get('/account/plan'),
      businessProfile: () => api.get('/account/business-profile'),
      saveBusinessProfile: (answers) => api.put('/account/business-profile', answers),
      tds: (year) => api.get('/account/tds', { params: year ? { year } : {} }),
    },
    stats: {
      summary: () => api.get('/stats/summary'),
      monthly: () => api.get('/stats/monthly'),
      categories: () => api.get('/stats/categories'),
      deductions: () => api.get('/stats/deductions'),
      // No year: the current tax year where the business is.
      taxEstimate: () => api.get('/stats/tax-estimate'),
      income: () => api.get('/stats/income'),
      // What UPI costs an Indian merchant (India only; {applies:false} elsewhere).
      upi: () => api.get('/stats/upi'),
    },
    bank: {
      connections: () => api.get('/bank/connections'),
      setFlow: (transactionId, flowType) =>
        api.patch(`/bank/transactions/${transactionId}/flow`, { flow_type: flowType }),
    },
    // The monthly close (Zeno Books) and the questions Zeno asks to close it.
    close: {
      periods: () => api.get('/close/periods'),
      period: (id) => api.get(`/close/periods/${id}`),
      openPeriod: (year, month) => api.post('/close/periods', { year, month }),
      refresh: (id) => api.post(`/close/periods/${id}/refresh`),
      submit: (id) => api.post(`/close/periods/${id}/submit`),
      request: (id) => api.get(`/close/periods/${id}/request`),
      answerItem: (itemId, body) => api.post(`/close/request-items/${itemId}/answer`, body),
      itemEvidence: (itemId, formData) => api.post(`/close/request-items/${itemId}/evidence`, formData),
    },
    // Invoices: who owes the business, and the invoices behind it.
    invoices: {
      list: (status) => api.get('/invoices', { params: status ? { status } : {} }),
      receivables: () => api.get('/invoices/receivables'),
      get: (id) => api.get(`/invoices/${id}`),
      recordPayment: (id, body) => api.post(`/invoices/${id}/payments`, body),
    },
    team: {
      memberships: () => api.get('/team/memberships'),
      leave: (businessId) => api.post('/team/leave', { business_id: businessId }),
    },
    earlyAccess: {
      signup: (payload) => api.post('/early-access', payload),
    },
  };
}
