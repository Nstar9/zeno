/**
 * Whose books the signed-in person is acting in.
 *
 * Their own by default. A staff member or accountant picks a business they
 * were invited into; the choice is remembered here and sent on every API
 * request as the X-Business header, where the server checks it.
 */

import { getUser } from './auth';

const KEY = 'zeno_business';

export const getActingBusiness = () => {
  try {
    return localStorage.getItem(KEY) || null;
  } catch {
    return null;
  }
};

export const setActingBusiness = (businessId) => {
  try {
    if (businessId) localStorage.setItem(KEY, businessId);
    else localStorage.removeItem(KEY);
  } catch { /* private mode */ }
};

/** The membership behind the current choice, or null when in one's own books. */
export const actingMembership = () => {
  const id = getActingBusiness();
  if (!id) return null;
  const user = getUser();
  if (!user || id === user.id) return null;
  const found = (user.memberships || []).find((m) => m.business_id === id);
  if (!found) {
    // Invited access that has since been removed: fall back to one's own books.
    setActingBusiness(null);
    return null;
  }
  return found;
};

export const actingRole = () => actingMembership()?.role || 'owner';

/** The currency shown while acting in another business; null clears it. */
export const setActingCurrency = (currency) => {
  try {
    const before = localStorage.getItem('zeno_business_currency');
    if (currency) localStorage.setItem('zeno_business_currency', currency);
    else localStorage.removeItem('zeno_business_currency');
    if (before !== (currency || null)) window.dispatchEvent(new CustomEvent('preferencesChanged'));
  } catch { /* private mode */ }
};
