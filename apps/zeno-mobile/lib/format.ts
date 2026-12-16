/** Money in the customer's currency: ₹12,00,000 in India, $1,200,000 in the US. */
const LOCALES: Record<string, string> = { USD: 'en-US', INR: 'en-IN', EUR: 'de-DE', GBP: 'en-GB', CAD: 'en-CA', AUD: 'en-AU' };
const SYMBOLS: Record<string, string> = { USD: '$', INR: '₹', EUR: '€', GBP: '£', CAD: 'CA$', AUD: 'A$' };

export function formatCurrency(amount?: number | string | null, currency = 'USD') {
  const n = Number(amount ?? 0);
  const code = (currency || 'USD').toUpperCase();
  const safe = Number.isNaN(n) ? 0 : n;
  const digits = code === 'INR' || code === 'JPY' ? 0 : 2;
  try {
    return new Intl.NumberFormat(LOCALES[code] || 'en-US', {
      style: 'currency',
      currency: code,
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    }).format(safe);
  } catch {
    return `${SYMBOLS[code] || `${code} `}${safe.toFixed(digits)}`;
  }
}

export function formatDate(value?: string | null) {
  if (!value) return '—';
  const d = new Date(value.length === 10 ? `${value}T00:00:00` : value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
}

export function formatShortDate(value?: string | null) {
  if (!value) return '';
  const d = new Date(value.length === 10 ? `${value}T00:00:00` : value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}

export function monthLabel(isoDate: string) {
  const d = new Date(`${isoDate}T00:00:00`);
  return d.toLocaleDateString(undefined, { month: 'long', year: 'numeric' });
}
