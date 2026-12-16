import axios from 'axios';
import { setToken, clearSession, isPublicAppPath } from '../utils/auth';
import { getActingBusiness } from '../utils/business';

// Use environment variable, fallback to localhost
const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:5001';

// Ensure /api is always appended if not already there
const baseURL = API_BASE_URL.endsWith('/api') ? API_BASE_URL : `${API_BASE_URL}/api`;

console.log('🔗 API connecting to:', baseURL); // For debugging

// Create axios instance
const api = axios.create({
  baseURL: baseURL,
  headers: {
    'Content-Type': 'application/json',
  },
  withCredentials: true, // Important for CORS with credentials
});

// Add token to requests automatically
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    // Whose books this request is in (utils/business). Absent means one's own.
    const business = getActingBusiness();
    if (business) {
      config.headers['X-Business'] = business;
    }
    
    // Don't set Content-Type for FormData - let axios set it automatically with boundary
    if (config.data instanceof FormData) {
      delete config.headers['Content-Type'];
    }
    
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Handle 401 errors — try refresh token before logging out
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    if (error.response?.status === 401 && !original._retry) {
      original._retry = true;
      const refreshToken = localStorage.getItem('refresh_token');
      if (refreshToken) {
        try {
          const res = await axios.post(
            `${baseURL}/auth/refresh`,
            {},
            { headers: { Authorization: `Bearer ${refreshToken}` } }
          );
          const newToken = res.data.access_token;
          setToken(newToken);
          original.headers.Authorization = `Bearer ${newToken}`;
          return api(original);
        } catch {
          // Refresh failed — fall through to logout
        }
      }
      clearSession();
      const path = window.location.pathname;
      if (!isPublicAppPath(path) && path !== '/login' && path !== '/signup') {
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

// Auth endpoints
export const authAPI = {
  signup: (email, password, fullName) =>
    api.post('/auth/signup', { email, password, full_name: fullName }),
  
  login: (email, password) =>
    api.post('/auth/login', { email, password }),
  
  logout: () =>
    api.post('/auth/logout'),
  
  getCurrentUser: () =>
    api.get('/auth/me'),
  
  updateProfile: (data) =>
    api.put('/auth/me', data),

  // Asked for on the sign-in page so the Google button can go straight to
  // Google rather than through our API for a redirect.
  googleUrl: () =>
    api.get('/auth/google/url'),
};

// Receipt endpoints
export const receiptAPI = {
  upload: (formData) =>
    api.post('/receipts/upload', formData),

  getAll: (params) =>
    api.get('/receipts/', { params }),
  
  getById: (id) =>
    api.get(`/receipts/${id}`),
  
  update: (id, data) =>
    api.put(`/receipts/${id}`, data),
  
  delete: (id) =>
    api.delete(`/receipts/${id}`),
};

export const duplicateAPI = {
  merge: (data) =>
    api.post('/duplicates/merge', data),

  dismiss: (data) =>
    api.post('/duplicates/dismiss', data),
};

// Export endpoints
export const exportAPI = {
  excel: (dateRange) =>
    api.post('/exports/excel', dateRange, { responseType: 'blob' }),

  csv: (dateRange) =>
    api.post('/exports/csv', dateRange, { responseType: 'blob' }),

  pdf: (dateRange) =>
    api.post('/exports/pdf', dateRange, { responseType: 'blob' }),
};

// Account privacy endpoints (data rights: export everything / delete account)
export const accountAPI = {
  // Downloads all data Zeno holds on the user as one JSON file.
  exportData: () =>
    api.get('/account/export', { responseType: 'blob' }),

  // Permanently deletes the account. Requires the user's exact email to confirm.
  deleteAccount: (confirmEmail) =>
    api.delete('/account', { data: { confirm_email: confirmEmail } }),

  // Real storage usage: { receipt_count, storage_bytes }.
  storageUsage: () =>
    api.get('/account/storage'),

  // The business's answers, and whether Zeno Books fits it.
  businessProfile: () => api.get('/account/business-profile'),
  saveBusinessProfile: (answers) => api.put('/account/business-profile', answers),

  plan: () =>
    api.get('/account/plan'),
};

// Email receipt forwarding (Pro)
export const emailReceiptAPI = {
  getAddress: () => api.get('/email-receipts/address'),
};

// Founder admin (requires ADMIN_EMAILS on server)
export const adminAPI = {
  overview: () => api.get('/admin/overview'),
  users: (limit = 100, includeTest = false) =>
    api.get('/admin/users', { params: { limit, include_test: includeTest ? '1' : '0' } }),
  closes: (days = 90, includeTest = false) =>
    api.get('/admin/closes', { params: { days, include_test: includeTest ? '1' : '0' } }),
  startPilot: (userId, body) => api.post(`/admin/users/${userId}/pilot`, body),
  endPilot: (userId, reason) => api.delete(`/admin/users/${userId}/pilot`, { data: { reason } }),
  modelCosts: (days = 30) => api.get('/admin/model-costs', { params: { days } }),
  staff: () => api.get('/admin/staff'),
  grantReviewer: (userId, reason) => api.post(`/admin/users/${userId}/reviewer`, { reason }),
  revokeReviewer: (userId, reason) => api.delete(`/admin/users/${userId}/reviewer`, { data: { reason } }),
  assignCustomer: (reviewerId, customerId) => api.post(`/admin/reviewers/${reviewerId}/customers`, { customer_id: customerId }),
  unassignCustomer: (reviewerId, customerId, reason) =>
    api.delete(`/admin/reviewers/${reviewerId}/customers/${customerId}`, { data: { reason } }),
};

// Stripe billing — plan is 'tax' | 'books', interval 'monthly' | 'annual'
export const billingAPI = {
  status: () => api.get('/billing/status'),
  checkout: (plan = 'tax', interval = 'monthly') =>
    api.post('/billing/checkout', { plan, interval }),
  portal: () => api.post('/billing/portal'),
};

// Stats endpoints
export const statsAPI = {
  summary: () =>
    api.get('/stats/summary'),
  
  monthly: () =>
    api.get('/stats/monthly'),
  
  categories: () =>
    api.get('/stats/categories'),
};

// Budget endpoints
export const budgetAPI = {
  getAll: () =>
    api.get('/budgets/'),
  
  create: (data) =>
    api.post('/budgets/', data),
  
  update: (id, data) =>
    api.put(`/budgets/${id}`, data),
  
  delete: (id) =>
    api.delete(`/budgets/${id}`),
};

export const goalsAPI = {
  getAll: () => api.get('/goals/'),
  templates: () => api.get('/goals/templates'),
  create: (data) => api.post('/goals/', data),
  update: (id, data) => api.put(`/goals/${id}`, data),
  delete: (id) => api.delete(`/goals/${id}`),
};

// Early access waitlist (public endpoint — no auth token required)
export const earlyAccessAPI = {
  signup: (data) => api.post('/early-access/', data),
};

// Bank connections + transaction matching (catch feature)
export const bankAPI = {
  linkToken: (body) => api.post('/bank/link-token', body || {}),
  exchange: (publicToken, institutionName) =>
    api.post('/bank/exchange', { public_token: publicToken, institution_name: institutionName }),
  // India: a consent approved on the Account Aggregator's page.
  completeConsent: (consentId) => api.post('/bank/exchange', { provider: 'setu_aa', consent_id: consentId }),
  providers: (country) => api.get('/bank/providers', { params: country ? { country } : {} }),
  sync: () => api.post('/bank/sync'),
  connections: () => api.get('/bank/connections'),
  disconnect: (connectionId) => api.delete(`/bank/connections/${connectionId}`),
  transactions: (status, limit = 50) =>
    api.get('/bank/transactions', { params: { ...(status ? { status } : {}), limit } }),
  dismiss: (transactionId) => api.post(`/bank/transactions/${transactionId}/dismiss`),
  match: (transactionId, receiptId) =>
    api.post(`/bank/transactions/${transactionId}/match`, { receipt_id: receiptId }),
  subscriptions: () => api.get('/bank/subscriptions'),
};

// Ask Zeno chat
export const chatAPI = {
  send: (message, history) =>
    api.post('/chat', { message, history }, { timeout: 60000 }),
};

export default api;