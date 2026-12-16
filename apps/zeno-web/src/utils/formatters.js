// Get currency symbol for different currencies
export const getCurrencySymbol = (currency) => {
  const symbols = {
    'USD': '$',
    'EUR': '€',
    'GBP': '£',
    'INR': '₹',
    'JPY': '¥',
    'CAD': 'C$',
    'AUD': 'A$'
  };
  return symbols[currency] || '$';
};

// Format currency based on user preference
export const formatCurrency = (amount, currency = 'USD', locale = 'en-US') => {
  // Currency-specific locales for better formatting
  const localeMap = {
    'USD': 'en-US',
    'EUR': 'de-DE',
    'GBP': 'en-GB',
    'INR': 'en-IN',
    'JPY': 'ja-JP',
    'CAD': 'en-CA',
    'AUD': 'en-AU'
  };

  const selectedLocale = localeMap[currency] || locale;
  
  // Special handling for INR (Indian Rupees use different formatting)
  if (currency === 'INR') {
    return new Intl.NumberFormat(selectedLocale, {
      style: 'currency',
      currency: currency,
      minimumFractionDigits: 0,
      maximumFractionDigits: 0
    }).format(amount || 0);
  }
  
  // Special handling for JPY (Japanese Yen typically doesn't show decimals)
  if (currency === 'JPY') {
    return new Intl.NumberFormat(selectedLocale, {
      style: 'currency',
      currency: currency,
      minimumFractionDigits: 0,
      maximumFractionDigits: 0
    }).format(amount || 0);
  }

  return new Intl.NumberFormat(selectedLocale, {
    style: 'currency',
    currency: currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2
  }).format(amount || 0);
};

/**
 * Parse a value that may be a date-only string into a Date in LOCAL time.
 *
 * `new Date('2026-08-28')` is parsed as UTC midnight and then rendered in the
 * viewer's timezone, so anyone west of UTC sees 27 August. In an expense
 * tracker that is a cosmetic annoyance. In a tax product it is a correctness
 * bug: a receipt dated 1 January displays -- and gets reasoned about -- as 31
 * December, in the previous tax year.
 *
 * A transaction_date has no time and no timezone. It is a calendar date, and
 * it must render as the same calendar date everywhere on earth.
 */
const parseDateValue = (value) => {
  if (value instanceof Date) return value;
  if (typeof value === 'string') {
    const dateOnly = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value.trim());
    if (dateOnly) {
      const [, y, m, d] = dateOnly;
      return new Date(Number(y), Number(m) - 1, Number(d));
    }
  }
  return new Date(value);
};

// Format date based on user preference
export const formatDate = (dateString, dateFormat = 'MM/DD/YYYY') => {
  if (!dateString) return '';
  
  const date = parseDateValue(dateString);
  
  // If invalid date, return empty string
  if (isNaN(date.getTime())) return '';
  
  const formatMap = {
    'MM/DD/YYYY': {
      month: '2-digit',
      day: '2-digit',
      year: 'numeric'
    },
    'DD/MM/YYYY': {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric'
    },
    'YYYY-MM-DD': {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit'
    }
  };

  const options = formatMap[dateFormat] || formatMap['MM/DD/YYYY'];
  return date.toLocaleDateString('en-US', options);
};

// Format long date with month names
export const formatLongDate = (dateString, locale = 'en-US') => {
  if (!dateString) return '';
  
  const date = parseDateValue(dateString);
  
  // If invalid date, return empty string
  if (isNaN(date.getTime())) return '';
  
  return date.toLocaleDateString(locale, {
    month: 'short',
    day: 'numeric',
    year: 'numeric'
  });
};

// Format time
export const formatTime = (dateString, locale = 'en-US') => {
  if (!dateString) return '';
  
  const date = parseDateValue(dateString);
  
  // If invalid date, return empty string
  if (isNaN(date.getTime())) return '';
  
  return date.toLocaleTimeString(locale, {
    hour: '2-digit',
    minute: '2-digit'
  });
};

// Get user preferences from localStorage
export const getUserPreferences = () => {
  let prefs = { currency: 'USD', dateFormat: 'MM/DD/YYYY', theme: 'auto' };
  const stored = localStorage.getItem('userPreferences');
  if (stored) {
    try {
      prefs = { ...prefs, ...JSON.parse(stored) };
    } catch (e) {
      console.error('Error parsing user preferences:', e);
    }
  }
  // Acting in another business's books: their currency, not the viewer's
  // own preference. Set by the Layout from the business's plan; cleared
  // when the person goes back to their own books.
  try {
    const acting = localStorage.getItem('zeno_business_currency');
    if (acting) prefs = { ...prefs, currency: acting };
  } catch { /* private mode */ }
  return prefs;
};

// Save user preferences to localStorage
export const saveUserPreferences = (preferences) => {
  try {
    localStorage.setItem('userPreferences', JSON.stringify(preferences));
    // Dispatch custom event so other components can react to preference changes
    window.dispatchEvent(new CustomEvent('preferencesChanged', { detail: preferences }));
  } catch (e) {
    console.error('Error saving user preferences:', e);
  }
};

// Helper to get currency for current user
export const getCurrentCurrency = () => {
  const prefs = getUserPreferences();
  return prefs.currency || 'USD';
};

// Helper to get date format for current user
export const getCurrentDateFormat = () => {
  const prefs = getUserPreferences();
  return prefs.dateFormat || 'MM/DD/YYYY';
};

