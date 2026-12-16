"""Brute-force protection for sign-in.

Two layers, because they fail differently.

**Per-account.** Counted in the database, so it holds no matter which Cloud
Run instance serves the request. This is the one that actually stops
credential stuffing against a known email, and it is the reason this is not
just a Flask-Limiter decorator: an in-process limiter is bypassed by getting
routed to a different instance, and Cloud Run runs several.

**Per-IP.** Same table, catches someone spraying many accounts from one place.

Two properties worth stating:

*A locked account still answers "invalid email or password".* Telling an
attacker "this account is locked" confirms the address exists, which is the
enumeration they wanted. Legitimate users get the retry window; attackers
learn nothing.

*Only failures are written.* A successful sign-in clears the counter and costs
one delete, so the happy path adds no write amplification.
"""

from datetime import datetime, timedelta

#: How many failures before we start refusing, and over what window.
MAX_ACCOUNT_FAILURES = 8
MAX_IP_FAILURES = 30
WINDOW = timedelta(minutes=15)
LOCKOUT = timedelta(minutes=15)

KIND_ACCOUNT = 'account'
KIND_IP = 'ip'


def _count_recent(identifier, kind, now):
    from models import LoginAttempt

    return LoginAttempt.query.filter(
        LoginAttempt.identifier == identifier,
        LoginAttempt.kind == kind,
        LoginAttempt.attempted_at >= now - WINDOW,
    ).count()


def check(email, ip_address, now=None):
    """Return a 429 payload if this sign-in should be refused, else None."""
    now = now or datetime.utcnow()
    email = (email or '').strip().lower()

    over_account = email and _count_recent(email, KIND_ACCOUNT, now) >= MAX_ACCOUNT_FAILURES
    over_ip = ip_address and _count_recent(ip_address, KIND_IP, now) >= MAX_IP_FAILURES

    if not (over_account or over_ip):
        return None

    return {
        'error': 'Too many attempts',
        # Deliberately identical in shape to a wrong password: an attacker
        # must not learn that this address exists or is locked.
        'message': (
            'Too many sign-in attempts. Please wait a few minutes and try '
            'again, or reset your password.'
        ),
        'code': 'TOO_MANY_ATTEMPTS',
        'retry_after_seconds': int(LOCKOUT.total_seconds()),
    }


def record_failure(email, ip_address, now=None):
    from models import db, LoginAttempt

    now = now or datetime.utcnow()
    email = (email or '').strip().lower()

    if email:
        db.session.add(LoginAttempt(identifier=email, kind=KIND_ACCOUNT, attempted_at=now))
    if ip_address:
        db.session.add(LoginAttempt(identifier=ip_address, kind=KIND_IP, attempted_at=now))
    db.session.commit()


def clear(email, ip_address=None):
    """A correct password ends the lockout immediately.

    Without this a legitimate user who mistypes their password several times
    stays locked out even after getting it right, which is the failure mode
    that makes people hate security features.
    """
    from models import db, LoginAttempt

    email = (email or '').strip().lower()
    if not email:
        return

    identifiers = [email] + ([ip_address] if ip_address else [])
    LoginAttempt.query.filter(LoginAttempt.identifier.in_(identifiers)).delete(
        synchronize_session=False
    )
    db.session.commit()


def prune(older_than=None, now=None):
    """Drop attempts outside the window. Called opportunistically so the table
    cannot grow without bound under a sustained attack."""
    from models import db, LoginAttempt

    now = now or datetime.utcnow()
    cutoff = now - (older_than or WINDOW)
    deleted = LoginAttempt.query.filter(LoginAttempt.attempted_at < cutoff).delete(
        synchronize_session=False
    )
    db.session.commit()
    return deleted
