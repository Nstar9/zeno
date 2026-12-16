import { useState, useEffect } from 'react';
import { getUser, getToken } from '../utils/auth';
import { syncUserFromServer } from '../utils/session';

/** Live user profile from localStorage + zeno:user-updated events. */
export function useCurrentUser() {
  const [user, setUser] = useState(() => getUser());

  useEffect(() => {
    const refresh = () => setUser(getUser());
    const onUpdated = (e) => setUser(e.detail || getUser());

    window.addEventListener('zeno:user-updated', onUpdated);
    refresh();

    if (getToken() && !getUser()) {
      syncUserFromServer().then((u) => {
        if (u) setUser(u);
      });
    }

    return () => window.removeEventListener('zeno:user-updated', onUpdated);
  }, []);

  return user;
}

export function userDisplayName(user) {
  const name = (user?.full_name || user?.name || '').trim();
  return name || 'User';
}

export function userFirstName(user) {
  const name = userDisplayName(user);
  return name.split(' ')[0] || 'User';
}

export function userInitial(user) {
  return (userFirstName(user)[0] || 'U').toUpperCase();
}

export function userEmail(user) {
  return user?.email || '';
}
