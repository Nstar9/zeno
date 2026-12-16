"""Admin access (user list & product stats).

Admins are the emails listed in the ADMIN_EMAILS environment variable,
comma-separated. With it unset, nobody is an admin.
"""

import os


def admin_emails():
    raw = os.environ.get('ADMIN_EMAILS', '')
    return {e.strip().lower() for e in raw.split(',') if e.strip()}


def is_admin(user):
    if not user or not user.email:
        return False
    return user.email.strip().lower() in admin_emails()
