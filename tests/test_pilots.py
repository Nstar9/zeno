"""Pilot customers.

A pilot is the only way anyone gets a paid plan without paying, so the tests
protect the ways that could go wrong: a pilot that never ends, a pilot counted
as revenue, a real subscription overwritten, and a grant nobody can explain
later.
"""

import uuid
from datetime import datetime, timedelta

import pytest
from flask_jwt_extended import create_access_token

from models import db, PlanGrant, User
from utils.pilots import PilotError, end_pilot, grant_pilot
from utils.plan_limits import (
    BOOKS, FREE, get_plan_summary, has_tier, is_legacy_pro, is_pilot, plan_tier,
)

FOUNDER = 'founder@zeno.test'
NOW = datetime(2026, 9, 13, 10, 0)
REASON = 'First real close: August books for a design studio.'


@pytest.fixture
def founder(app, monkeypatch):
    monkeypatch.setenv('ADMIN_EMAILS', FOUNDER)
    with app.app_context():
        user = User(email=FOUNDER, full_name='Founder')
        user.set_password('TestPassword123')
        db.session.add(user)
        db.session.commit()
        token = create_access_token(identity=str(user.id))
        return {'id': user.id, 'headers': {'Authorization': f'Bearer {token}'}}


@pytest.fixture(autouse=True)
def fits_zeno_books(app, test_user):
    """The test business answers the Zeno Books questions as a fit, so these
    tests are about pilots. Eligibility has its own tests (test_eligibility)."""
    from utils.eligibility import save_profile

    with app.app_context():
        save_profile(db.session.get(User, test_user), {
            'entity_type': 'sole_proprietor', 'country': 'US', 'primary_currency': 'USD',
            'has_employees': False, 'holds_inventory': False, 'multiple_currencies': False,
        })


def _user(**kwargs):
    user = User(email=f'{uuid.uuid4()}@studio.dev', full_name='Maya')
    for key, value in kwargs.items():
        setattr(user, key, value)
    return user


# --- entitlement -----------------------------------------------------------------

def test_a_pilot_is_entitled_until_it_ends_and_not_a_moment_after():
    now = datetime.utcnow()
    live = _user(subscription_status='pilot', plan_tier='books', pilot_ends_at=now + timedelta(hours=1))
    assert plan_tier(live) == BOOKS and has_tier(live, BOOKS) and is_pilot(live)

    ended = _user(subscription_status='pilot', plan_tier='books', pilot_ends_at=now - timedelta(seconds=1))
    assert plan_tier(ended) == FREE and not is_pilot(ended)

    # Every pilot ends. One without an end date is not a pilot.
    endless = _user(subscription_status='pilot', plan_tier='books', pilot_ends_at=None)
    assert plan_tier(endless) == FREE


def test_a_pilot_is_never_mistaken_for_a_paying_customer(app, test_user):
    with app.app_context():
        user = db.session.get(User, test_user)
        user.subscription_status = 'pilot'
        user.plan_tier = 'books'
        user.pilot_ends_at = datetime(2026, 12, 12, 9, 0) if datetime.utcnow() < datetime(2026, 12, 12) \
            else datetime.utcnow() + timedelta(days=30)
        db.session.commit()

        summary = get_plan_summary(user)
        assert summary['is_pilot'] is True
        assert summary['price_monthly'] == 0
        assert 'pilot until' in summary['plan_note'] and 'no charge' in summary['plan_note']
        assert not is_legacy_pro(user)


# --- granting and ending -----------------------------------------------------------

def test_granting_a_pilot_records_who_why_and_until_when(app, test_user, founder):
    with app.app_context():
        user = db.session.get(User, test_user)
        grant = grant_pilot(user, BOOKS, 90, f'  {REASON}  ', founder['id'], now=NOW)

        assert (user.subscription_status, user.plan_tier) == ('pilot', 'books')
        assert user.pilot_ends_at == NOW + timedelta(days=90)
        assert grant.reason == REASON
        assert grant.granted_by == str(founder['id'])
        assert grant.ends_at == NOW + timedelta(days=90) and grant.ended_at is None


@pytest.mark.parametrize('tier, days, reason', [
    (BOOKS, 90, 'short'),
    ('platinum', 90, REASON),
    ('free', 30, REASON),
    (BOOKS, 0, REASON),
    (BOOKS, 181, REASON),
    (BOOKS, 'ninety', REASON),
])
def test_a_pilot_needs_a_reason_a_real_plan_and_a_sane_length(app, test_user, founder, tier, days, reason):
    with app.app_context():
        user = db.session.get(User, test_user)
        with pytest.raises(PilotError):
            grant_pilot(user, tier, days, reason, founder['id'])
        assert user.subscription_status != 'pilot'
        assert PlanGrant.query.count() == 0


def test_a_paying_customer_cannot_be_turned_into_a_pilot(app, test_user, founder):
    with app.app_context():
        user = db.session.get(User, test_user)
        user.subscription_status, user.plan_tier = 'active', 'tax'
        db.session.commit()
        with pytest.raises(PilotError):
            grant_pilot(user, BOOKS, 30, REASON, founder['id'])
        assert (user.subscription_status, user.plan_tier) == ('active', 'tax')


def test_extending_a_pilot_ends_the_old_grant_on_the_record(app, test_user, founder):
    with app.app_context():
        user = db.session.get(User, test_user)
        first = grant_pilot(user, BOOKS, 30, REASON, founder['id'], now=NOW)
        second = grant_pilot(user, BOOKS, 60, 'Extended to cover the September close too.',
                             founder['id'], now=NOW + timedelta(days=20))
        assert first.ended_at == NOW + timedelta(days=20)
        assert first.end_reason == 'Replaced by a new pilot grant.'
        assert second.ended_at is None
        assert user.pilot_ends_at == NOW + timedelta(days=80)
        assert PlanGrant.query.filter_by(user_id=test_user, ended_at=None).count() == 1


def test_ending_a_pilot_early_is_on_the_record(app, test_user, founder):
    with app.app_context():
        user = db.session.get(User, test_user)
        grant = grant_pilot(user, BOOKS, 90, REASON, founder['id'])
        with pytest.raises(PilotError):
            end_pilot(user, 'done', founder['id'])

        end_pilot(user, 'The studio moved to another bookkeeper.', founder['id'])
        assert (user.subscription_status, user.plan_tier, user.pilot_ends_at) == ('free', None, None)
        assert grant.end_reason == 'The studio moved to another bookkeeper.'
        assert grant.ended_by == str(founder['id']) and grant.ended_at is not None

        with pytest.raises(PilotError):
            end_pilot(user, 'Ending it a second time.', founder['id'])


def test_a_pilot_who_pays_becomes_a_customer(app, test_user, founder):
    from routes.billing import _handle_checkout_completed

    with app.app_context():
        user = db.session.get(User, test_user)
        grant = grant_pilot(user, BOOKS, 90, REASON, founder['id'])
        _handle_checkout_completed({
            'client_reference_id': str(test_user),
            'metadata': {'user_id': str(test_user), 'plan_tier': 'books', 'plan_interval': 'monthly'},
            'customer': 'cus_test', 'subscription': 'sub_test',
        })
        user = db.session.get(User, test_user)
        assert (user.subscription_status, user.plan_tier) == ('active', 'books')
        assert user.pilot_ends_at is None and not is_pilot(user)
        grant = db.session.get(PlanGrant, grant.id)
        assert (grant.ended_by, grant.end_reason) == ('billing', 'Became a paying customer.')


def test_a_pilot_can_still_check_out_but_a_subscriber_cannot(app, client, test_user, auth_headers, founder, monkeypatch):
    import routes.billing

    monkeypatch.setattr(routes.billing, '_stripe_configured', lambda: True)
    with app.app_context():
        grant_pilot(db.session.get(User, test_user), BOOKS, 30, REASON, founder['id'])
    assert client.get('/api/billing/status', headers=auth_headers).json['checkout_available'] is True

    with app.app_context():
        user = db.session.get(User, test_user)
        user.subscription_status, user.pilot_ends_at = 'active', None
        db.session.commit()
    assert client.get('/api/billing/status', headers=auth_headers).json['checkout_available'] is False


# --- the founder's controls ----------------------------------------------------------

def test_only_the_founder_starts_or_ends_a_pilot(app, client, test_user, auth_headers, founder):
    body = {'tier': 'books', 'days': 30, 'reason': REASON}
    assert client.post(f'/api/admin/users/{test_user}/pilot', headers=auth_headers, json=body).status_code == 403
    assert client.post(f'/api/admin/users/{uuid.uuid4()}/pilot', headers=founder['headers'], json=body).status_code == 404

    refused = client.post(f'/api/admin/users/{test_user}/pilot', headers=founder['headers'],
                          json={**body, 'reason': 'x'})
    assert refused.status_code == 400 and refused.json['code'] == 'PILOT_NOT_ALLOWED'

    started = client.post(f'/api/admin/users/{test_user}/pilot', headers=founder['headers'], json=body)
    assert started.status_code == 201 and started.json['plan']['is_pilot'] is True

    totals = client.get('/api/admin/overview', headers=founder['headers']).json['totals']
    assert (totals['pilots'], totals['pro']) == (1, 0)
    row = next(u for u in client.get('/api/admin/users?include_test=1', headers=founder['headers']).json['users']
               if u['id'] == str(test_user))
    assert row['is_pilot'] is True and row['pilot_ends_at']

    assert client.delete(f'/api/admin/users/{test_user}/pilot', headers=auth_headers,
                         json={'reason': 'Not the founder.'}).status_code == 403
    ended = client.delete(f'/api/admin/users/{test_user}/pilot', headers=founder['headers'],
                          json={'reason': 'Pilot finished early by agreement.'})
    assert ended.status_code == 200 and ended.json['plan']['is_pilot'] is False
