"""Plan tier resolution, gating, and the grandfathering promise.

The single most important test in this file is
test_legacy_pro_user_keeps_everything: we promised the original $8 Pro
cohort that they keep every feature at that price forever.
If that test ever fails, we broke a promise.
"""

import uuid

import pytest

from models import db, User
from utils.plan_limits import (
    BOOKS,
    FAIR_USE_HOURLY_SCANS,
    FAIR_USE_MONTHLY_SCANS,
    FREE,
    LEGACY_PRO_PRICE_MONTHLY,
    PRICING,
    check_fair_use,
    TAX,
    get_plan_summary,
    has_tier,
    is_legacy_pro,
    is_paid,
    is_pro,
    plan_tier,
    tier_required_error,
)


def _user(**kwargs):
    """An unsaved User — tier resolution is pure and needs no database."""
    u = User(email=f'{uuid.uuid4()}@example.com', full_name='Test')
    for k, v in kwargs.items():
        setattr(u, k, v)
    return u


# --- tier resolution -------------------------------------------------------

def test_new_user_is_free():
    assert plan_tier(_user()) == FREE
    assert not is_paid(_user())


def test_none_user_is_free():
    assert plan_tier(None) == FREE
    assert not has_tier(None, TAX)


def test_tax_subscriber():
    u = _user(subscription_status='active', plan_tier='tax')
    assert plan_tier(u) == TAX
    assert has_tier(u, TAX)
    assert not has_tier(u, BOOKS)


def test_books_subscriber_gets_everything_below():
    u = _user(subscription_status='active', plan_tier='books')
    assert plan_tier(u) == BOOKS
    assert has_tier(u, BOOKS)
    assert has_tier(u, TAX)
    assert has_tier(u, FREE)


@pytest.mark.parametrize('status', ['free', 'cancelled', 'expired', None])
def test_inactive_subscription_falls_back_to_free(status):
    """A recorded tier means nothing once the subscription lapses."""
    u = _user(subscription_status=status, plan_tier='books')
    assert plan_tier(u) == FREE
    assert not is_paid(u)


def test_trialing_counts_as_paid():
    u = _user(subscription_status='trialing', plan_tier='tax')
    assert plan_tier(u) == TAX


def test_unknown_tier_string_is_treated_as_legacy_not_crash():
    u = _user(subscription_status='active', plan_tier='enterprise-typo')
    assert plan_tier(u) == TAX


# --- the grandfathering promise -------------------------------------------

def test_legacy_pro_user_keeps_everything():
    """Active subscription, no plan_tier == the retired $8 Pro plan."""
    u = _user(subscription_status='active', plan_tier=None)

    assert plan_tier(u) == TAX
    assert is_legacy_pro(u)
    assert is_pro(u)
    assert has_tier(u, TAX), 'legacy Pro must keep every Zeno Tax feature'
    assert not has_tier(u, BOOKS), 'legacy Pro does not include a human close'

    summary = get_plan_summary(u)
    assert summary['price_monthly'] == LEGACY_PRO_PRICE_MONTHLY == 8
    assert summary['is_legacy_pro'] is True
    assert 'legacy_note' in summary


def test_paying_tier_user_is_not_flagged_legacy():
    u = _user(subscription_status='active', plan_tier='tax')
    assert not is_legacy_pro(u)
    assert get_plan_summary(u)['price_monthly'] == PRICING[TAX]['monthly'] == 29


# --- gating ----------------------------------------------------------------

def test_free_user_is_blocked_from_a_tax_feature():
    err = tier_required_error(_user(), 'Bank sync', TAX)
    assert err is not None
    assert err['code'] == 'PLAN_REQUIRED'
    assert err['required_tier'] == TAX
    assert err['current_tier'] == FREE
    assert '$29' in err['message']
    assert 'Bank sync' in err['message']


def test_tax_user_is_blocked_from_a_books_feature():
    u = _user(subscription_status='active', plan_tier='tax')
    err = tier_required_error(u, 'Reviewed monthly close', BOOKS)
    assert err is not None
    assert err['required_tier'] == BOOKS
    assert err['current_tier'] == TAX
    assert '$199' in err['message']


def test_entitled_user_gets_no_error():
    u = _user(subscription_status='active', plan_tier='books')
    assert tier_required_error(u, 'Bank sync', TAX) is None
    assert tier_required_error(u, 'Monthly close', BOOKS) is None


# --- scanning is never gated again ----------------------------------------

def test_scans_are_unlimited_on_every_plan(app, test_user):
    """No scan cap in the plan summary, on any tier."""
    with app.app_context():
        user = db.session.get(User, test_user)
        summary = get_plan_summary(user)
        assert summary['ai_scans_limit'] is None
        assert summary['ai_scans_remaining'] is None
        assert summary['tier'] == FREE
        # still counted, for AI-cost monitoring
        assert summary['ai_scans_used'] == 0


def test_no_scan_paywall_function_remains():
    """A future change must not quietly reintroduce a scan paywall.

    check_fair_use is fine — it is a 429 rate limit with no upgrade path.
    A function that returns a 403 with a price on it is not.
    """
    import utils.plan_limits as pl
    assert not hasattr(pl, 'check_ai_scan_allowed')
    assert not hasattr(pl, 'FREE_AI_SCANS_PER_MONTH')


def test_user_to_dict_exposes_plan(app, test_user):
    with app.app_context():
        user = db.session.get(User, test_user)
        payload = user.to_dict()
        assert payload['plan']['tier'] == FREE
        assert payload['plan']['is_paid'] is False
        assert payload['plan']['prices'][TAX]['monthly'] == 29
        assert payload['plan']['prices'][BOOKS]['monthly'] == 199


# --- fair use is a rate limit, never an upsell ------------------------------

def test_normal_usage_never_trips_fair_use(app, test_user):
    """A busy freelancer files ~40 receipts a month. Nobody real hits this."""
    with app.app_context():
        user = db.session.get(User, test_user)
        assert check_fair_use(user) is None


def test_fair_use_ceilings_are_far_above_real_usage():
    for tier in (FREE, TAX, BOOKS):
        assert FAIR_USE_MONTHLY_SCANS[tier] >= 300
        assert FAIR_USE_HOURLY_SCANS[tier] >= 60
    # Paying customers get more headroom, never less.
    assert FAIR_USE_MONTHLY_SCANS[BOOKS] > FAIR_USE_MONTHLY_SCANS[TAX] > FAIR_USE_MONTHLY_SCANS[FREE]


def test_fair_use_block_is_not_an_upsell(app, test_user, monkeypatch):
    """The single most important property of this response.

    A customer who trips fair use needs a human, not a checkout page. If this
    test fails, someone turned an abuse control back into a paywall.
    """
    import utils.plan_limits as pl

    monkeypatch.setattr(pl, '_scan_count_since', lambda user_id, since: 10_000)

    with app.app_context():
        user = db.session.get(User, test_user)
        err = pl.check_fair_use(user)

    assert err is not None
    assert err['code'] == 'FAIR_USE_LIMIT'
    assert 'upgrade_url' not in err
    assert err['support_email'] == pl.SUPPORT_EMAIL
    body = ' '.join(str(v) for v in err.values()).lower()
    for word in ('upgrade', 'pro', 'plan', 'subscribe', '$29', '$199'):
        assert word not in body, f'fair-use response must not sell: found {word!r}'


def test_paid_users_are_also_subject_to_fair_use(app, test_user, monkeypatch, paid_user):
    """Abuse control applies to everyone; it just has more headroom."""
    import utils.plan_limits as pl

    monkeypatch.setattr(pl, '_scan_count_since', lambda user_id, since: 10_000)

    with app.app_context():
        user = db.session.get(User, paid_user)
        assert pl.check_fair_use(user) is not None
