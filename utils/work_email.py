"""Work-email validation for B2B products (e.g. Area 44)."""

import re

# Common personal / consumer mail hosts — not exhaustive, but blocks obvious abuse.
PERSONAL_EMAIL_DOMAINS = frozenset({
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
})

EMAIL_RE = re.compile(r'^[^@\s]+@([^@\s]+\.[^@\s]+)$')


def email_domain(email: str) -> str | None:
    if not email:
        return None
    match = EMAIL_RE.match(email.strip().lower())
    return match.group(1) if match else None


def is_work_email(email: str) -> bool:
    """True when the address looks like a company email (not a consumer provider)."""
    domain = email_domain(email)
    if not domain:
        return False
    if domain in PERSONAL_EMAIL_DOMAINS:
        return False
    # Block obvious free-subdomain patterns some providers use
    if domain.endswith('.mailinator.com') or domain.endswith('.guerrillamail.com'):
        return False
    return True


def work_email_error(email: str) -> str | None:
    """Return a user-facing error string, or None if the email is acceptable."""
    if not email or not email.strip():
        return 'Work email is required.'
    if not EMAIL_RE.match(email.strip().lower()):
        return 'Enter a valid email address.'
    if not is_work_email(email):
        return (
            'Area 44 is for businesses only. Please use your work email '
            '(e.g. you@yourcompany.com), not a personal address like Gmail or Outlook.'
        )
    return None
