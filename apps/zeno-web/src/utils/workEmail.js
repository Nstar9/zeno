/** Client-side work-email check (mirrors backend utils/work_email.py). */

const PERSONAL_DOMAINS = new Set([
  'gmail.com', 'googlemail.com',
  'yahoo.com', 'yahoo.co.uk', 'yahoo.co.in', 'ymail.com',
  'hotmail.com', 'hotmail.co.uk', 'outlook.com', 'live.com', 'msn.com',
  'icloud.com', 'me.com', 'mac.com',
  'aol.com', 'proton.me', 'protonmail.com', 'pm.me',
  'mail.com', 'gmx.com', 'gmx.net',
  'yandex.com', 'yandex.ru',
  'qq.com', '163.com', '126.com',
  'fastmail.com', 'tutanota.com', 'hey.com',
  'duck.com', 'mozmail.com',
]);

export function workEmailError(email) {
  const trimmed = (email || '').trim().toLowerCase();
  if (!trimmed) return 'Work email is required.';
  const parts = trimmed.split('@');
  if (parts.length !== 2 || !parts[0] || !parts[1].includes('.')) {
    return 'Enter a valid email address.';
  }
  const domain = parts[1];
  if (PERSONAL_DOMAINS.has(domain)) {
    return 'Area 44 is B2B only — use your work email (e.g. you@yourcompany.com), not Gmail or Outlook.';
  }
  return null;
}
