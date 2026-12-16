// Token management
export const setToken = (token) => {
  localStorage.setItem('token', token);
};

export const getToken = () => localStorage.getItem('token');

export const removeToken = () => {
  localStorage.removeItem('token');
};

export const setRefreshToken = (token) => {
  if (token) localStorage.setItem('refresh_token', token);
};

export const getRefreshToken = () => localStorage.getItem('refresh_token');

export const removeRefreshToken = () => {
  localStorage.removeItem('refresh_token');
};

export const isAuthenticated = () => !!getToken();

export const setSession = ({ accessToken, refreshToken, user }) => {
  if (accessToken) setToken(accessToken);
  if (refreshToken) setRefreshToken(refreshToken);
  if (user) setUser(user);
};

export const clearSession = () => {
  removeToken();
  removeUser();
  removeRefreshToken();
};

// User management
export const setUser = (user) => {
  localStorage.setItem('user', JSON.stringify(user));
};

export const getUser = () => {
  const user = localStorage.getItem('user');
  return user ? JSON.parse(user) : null;
};

export const removeUser = () => {
  localStorage.removeItem('user');
};

export const logout = () => {
  clearSession();
};

const PUBLIC_PREFIXES = [
  '/login',
  '/signup',
  '/auth/callback',
  '/pricing',
  '/about',
  '/privacy',
  '/terms',
  '/refunds',
  '/area44',
  '/blog',
  '/compare',
  '/features',
  '/for',
  '/request',
  '/accountant',
  '/invoice',
  '/join',
];

export const isPublicAppPath = (path) => {
  if (!path || path === '/') return true;
  return PUBLIC_PREFIXES.some((prefix) => path === prefix || path.startsWith(`${prefix}/`));
};