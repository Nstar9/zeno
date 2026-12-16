import toast from 'react-hot-toast';
import api, { billingAPI } from '../services/api';

const KEY = 'zeno_checkout_plan';

export function setCheckoutPlan(plan) {
  if (plan) sessionStorage.setItem(KEY, plan);
}

export function getCheckoutPlan() {
  return sessionStorage.getItem(KEY);
}

export function clearCheckoutPlan() {
  sessionStorage.removeItem(KEY);
}

/** After signup/login, redirect to Stripe checkout if user chose Pro. */
/**
 * Where someone should land after signing in.
 *
 * A brand-new account goes to the welcome flow rather than an empty
 * dashboard -- that emptiness was the gap between "every feature works" and
 * "a customer got value".
 *
 * Only an account with literally nothing is routed there. Someone who has
 * added data but not finished every step should not be pushed back through
 * onboarding on every login; they get the dashboard and can return via the
 * checklist card.
 *
 * Any failure falls through to the dashboard. A broken onboarding check must
 * never be the thing that stops someone reaching their own account.
 */
export async function landingRouteForUser() {
  try {
    const { data } = await api.get('/stats/onboarding');
    const untouched = !data.receipt_count && !data.transaction_count;
    return untouched && !data.complete ? '/welcome' : '/dashboard';
  } catch {
    return '/dashboard';
  }
}


export async function resolvePostAuthRedirect(navigate) {
  const plan = getCheckoutPlan();
  clearCheckoutPlan();

  if (plan !== 'pro') {
    navigate(await landingRouteForUser());
    return;
  }

  try {
    const res = await billingAPI.checkout();
    if (res.data?.url) {
      window.location.href = res.data.url;
      return;
    }
    toast.error('Could not start checkout — try again from Settings.');
  } catch {
    toast.error('Checkout unavailable — upgrade from Settings when ready.');
  }
  navigate('/settings?billing=upgrade');
}
