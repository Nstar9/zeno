"""Classify sign-ups on the admin page: real customers vs test accounts."""

from utils.admin_access import admin_emails

# Obvious dev/QA accounts that landed in production during testing.
TEST_DOMAIN_SUFFIXES = (
    '@example.com',
    '@test.com',
    '@local.com',
)

TEST_EMAILS = frozenset({
    'test1@test.com',
    'localtest@local.com',
})


def is_founder_email(email):
    return (email or '').strip().lower() in admin_emails()


def is_test_email(email):
    e = (email or '').strip().lower()
    if not e:
        return False
    if e in TEST_EMAILS:
        return True
    if e.startswith('prodcheck_') or e.startswith('localtest@'):
        return True
    return any(e.endswith(suffix) for suffix in TEST_DOMAIN_SUFFIXES)


def signup_kind(email):
    """founder | test | customer"""
    if is_founder_email(email):
        return 'founder'
    if is_test_email(email):
        return 'test'
    return 'customer'
