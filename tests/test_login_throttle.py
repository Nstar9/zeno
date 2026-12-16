"""Brute-force protection on sign-in.

Most of these guard a property rather than a behaviour. The one that matters
most is that a throttled account is indistinguishable from a wrong password:
telling an attacker "this account is locked" confirms the address exists,
which is exactly the enumeration they were probing for.
"""

from datetime import datetime, timedelta

import pytest

from models import db, LoginAttempt, User
from utils import login_throttle
from utils.login_throttle import (
    MAX_ACCOUNT_FAILURES,
    MAX_IP_FAILURES,
    WINDOW,
    check,
    clear,
    prune,
    record_failure,
)

EMAIL = 'throttle-test@example.com'
IP = '203.0.113.9'
PASSWORD = 'CorrectHorse123'


@pytest.fixture
def account(app):
    with app.app_context():
        user = User(email=EMAIL, full_name='Throttle Test')
        user.set_password(PASSWORD)
        db.session.add(user)
        db.session.commit()
    yield EMAIL
    with app.app_context():
        LoginAttempt.query.delete()
        db.session.commit()


def _login(client, email=EMAIL, password=PASSWORD, ip=IP):
    return client.post(
        '/api/auth/login',
        json={'email': email, 'password': password},
        headers={'X-Forwarded-For': ip},
    )


# --- the counter ----------------------------------------------------------

def test_a_fresh_account_is_not_throttled(app, account):
    with app.app_context():
        assert check(EMAIL, IP) is None


def test_the_account_locks_after_repeated_failures(app, account):
    with app.app_context():
        for _ in range(MAX_ACCOUNT_FAILURES):
            record_failure(EMAIL, IP)
        blocked = check(EMAIL, IP)

    assert blocked is not None
    assert blocked['code'] == 'TOO_MANY_ATTEMPTS'
    assert blocked['retry_after_seconds'] > 0


def test_a_lock_does_not_confirm_the_account_exists(app, account):
    """The property an attacker is actually probing for.

    If a locked account said "locked" while an unknown one said "invalid",
    enumeration is free -- so the throttled message must not reveal anything
    the wrong-password message does not.
    """
    with app.app_context():
        for _ in range(MAX_ACCOUNT_FAILURES):
            record_failure(EMAIL, IP)
        message = check(EMAIL, IP)['message'].lower()

    for leak in ('locked', 'account exists', 'disabled', 'suspended', 'found'):
        assert leak not in message, f'the throttle message leaks: {leak!r}'


def test_failures_age_out_of_the_window(app, account):
    with app.app_context():
        old = datetime.utcnow() - WINDOW - timedelta(minutes=1)
        for _ in range(MAX_ACCOUNT_FAILURES + 2):
            record_failure(EMAIL, IP, now=old)
        assert check(EMAIL, IP) is None, 'stale failures must not lock anyone out'


def test_one_ip_spraying_many_accounts_is_caught(app):
    """Per-account limits alone miss the attacker trying one password against
    a thousand different addresses."""
    with app.app_context():
        for i in range(MAX_IP_FAILURES):
            record_failure(f'victim{i}@example.com', IP)
        # A brand-new address from that IP is refused even though the account
        # itself has no failures.
        assert check('someone-else@example.com', IP) is not None


def test_a_correct_password_ends_the_lockout(app, account):
    """The failure mode that makes people hate security features: mistyping a
    few times and staying locked out after getting it right."""
    with app.app_context():
        for _ in range(MAX_ACCOUNT_FAILURES):
            record_failure(EMAIL, IP)
        assert check(EMAIL, IP) is not None

        clear(EMAIL, IP)
        assert check(EMAIL, IP) is None


def test_pruning_bounds_the_table(app, account):
    with app.app_context():
        old = datetime.utcnow() - WINDOW - timedelta(hours=1)
        for _ in range(5):
            record_failure(EMAIL, IP, now=old)
        record_failure(EMAIL, IP)

        removed = prune()
        assert removed >= 10  # 5 attempts x 2 rows (account + ip)
        assert check(EMAIL, IP) is None


# --- through the endpoint --------------------------------------------------

def test_wrong_passwords_eventually_return_429(app, client, account):
    for _ in range(MAX_ACCOUNT_FAILURES):
        assert _login(client, password='WrongPassword1').status_code == 401

    resp = _login(client, password='WrongPassword1')
    assert resp.status_code == 429
    assert resp.get_json()['code'] == 'TOO_MANY_ATTEMPTS'


def test_the_right_password_still_works_and_resets_the_count(app, client, account):
    for _ in range(MAX_ACCOUNT_FAILURES - 1):
        _login(client, password='WrongPassword1')

    assert _login(client).status_code == 200

    with app.app_context():
        assert check(EMAIL, IP) is None


def test_a_throttled_login_never_checks_the_password(app, client, account, monkeypatch):
    """The throttle runs before bcrypt, so a locked account costs an attacker
    a cheap 429 instead of making us burn a hash verify per attempt."""
    with app.app_context():
        for _ in range(MAX_ACCOUNT_FAILURES):
            record_failure(EMAIL, IP)

    calls = []
    original = User.check_password
    monkeypatch.setattr(
        User, 'check_password',
        lambda self, pw: calls.append(1) or original(self, pw),
    )

    assert _login(client).status_code == 429
    assert calls == [], 'password was verified despite being throttled'


def test_attempts_against_an_unknown_account_are_counted(app, client):
    """Otherwise an attacker learns which addresses exist by seeing which
    ones start returning 429."""
    unknown = 'nobody-here@example.com'
    for _ in range(MAX_ACCOUNT_FAILURES):
        assert _login(client, email=unknown, password='x').status_code == 401

    assert _login(client, email=unknown, password='x').status_code == 429

    with app.app_context():
        LoginAttempt.query.delete()
        db.session.commit()
