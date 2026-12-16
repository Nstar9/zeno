"""Who Zeno Books is for.

The rules decide who can buy a $199/month service and who is told, honestly,
that it is not for them. So the tests pin down both directions: every rule
refuses what it should, a fitting business is never refused, the data only
ever raises flags, and an override for a pilot is deliberate and on the record.
"""

import uuid
from datetime import date

import pytest
from flask_jwt_extended import create_access_token

from models import db, BankConnection, BankTransaction, BusinessProfile, ClosePeriod, PlanGrant, Receipt, User
from utils import eligibility
from utils.crypto import encrypt_token
from utils.eligibility import (
    EligibilityError, books_fit, declared_reasons, observe, observed_flags, save_profile, validate_profile,
)
from utils.pilots import PilotError, grant_pilot

TODAY = date(2026, 9, 13)
FITS = {'entity_type': 'single_member_llc', 'country': 'US', 'primary_currency': 'USD',
        'has_employees': False, 'holds_inventory': False, 'multiple_currencies': False}
FOUNDER = 'founder@zeno.test'


def _profile(**overrides):
    return BusinessProfile(**{**FITS, **overrides})


# --- what the business tells us ----------------------------------------------------

def test_a_fitting_business_is_never_refused():
    assert declared_reasons(_profile()) == []
    assert declared_reasons(_profile(entity_type='sole_proprietor')) == []


@pytest.mark.parametrize('overrides, code', [
    ({'entity_type': 's_corp'}, 'entity'),
    ({'entity_type': 'multi_member_llc'}, 'entity'),
    ({'country': 'GB', 'primary_currency': 'GBP'}, 'country'),
    ({'has_employees': True}, 'employees'),
    ({'holds_inventory': True}, 'inventory'),
    ({'multiple_currencies': True}, 'currency'),
    ({'primary_currency': 'EUR'}, 'currency'),
])
def test_each_rule_says_exactly_why(overrides, code):
    reasons = declared_reasons(_profile(**overrides))
    assert code in [r['code'] for r in reasons]
    assert all(r['message'] for r in reasons)


def test_an_unanswered_business_is_asked_not_refused():
    assert [r['code'] for r in declared_reasons(None)] == ['not_answered']


@pytest.mark.parametrize('overrides', [
    {'entity_type': 'freelancer'}, {'country': 'USA'}, {'primary_currency': 'dollars'},
    {'has_employees': 'no'}, {'holds_inventory': None}, {'multiple_currencies': 0},
])
def test_answers_are_validated_not_guessed(overrides):
    with pytest.raises(EligibilityError):
        validate_profile({**FITS, **overrides})


# --- what the data shows -------------------------------------------------------------

def _connection(user_id):
    conn = BankConnection(user_id=user_id, provider='plaid', external_item_id=f'i-{uuid.uuid4()}',
                          access_token_encrypted=encrypt_token('t'), institution_name='Bank')
    db.session.add(conn)
    db.session.flush()
    return conn


def _txn(user_id, conn, name, amount, when, currency='USD'):
    db.session.add(BankTransaction(user_id=user_id, connection_id=conn.id, provider='plaid',
                                   external_transaction_id=f't-{uuid.uuid4()}', name=name, amount=amount,
                                   date=when, iso_currency=currency))


def test_the_data_raises_flags_for_volume_currencies_and_payroll(app, test_user, monkeypatch):
    monkeypatch.setattr(eligibility, 'MAX_MONTHLY_TRANSACTIONS', 3)
    with app.app_context():
        conn = _connection(test_user)
        for month in (6, 7, 8):
            for day in range(1, 6):
                _txn(test_user, conn, 'VENDOR', 20.00, date(2026, month, day))
        _txn(test_user, conn, 'GUSTO PAYROLL', 2400.00, date(2026, 8, 15))
        _txn(test_user, conn, 'WISE EUR PAYMENT', -300.00, date(2026, 7, 20), currency='EUR')
        _txn(test_user, conn, 'OUTSIDE THE WINDOW', 20.00, date(2026, 9, 2))
        db.session.commit()

        observed = observe(test_user, today=TODAY)
        assert [m['month'] for m in observed['months']] == ['2026-06', '2026-07', '2026-08']
        assert [m['transactions'] for m in observed['months']] == [5, 6, 6]
        assert observed['currencies'] == ['EUR', 'USD'] and observed['payroll_payments'] == 1
        assert {f['code'] for f in observed_flags(observed)} == {'volume', 'currencies', 'payroll'}


def test_flags_never_make_a_fitting_business_ineligible(app, test_user):
    with app.app_context():
        user = db.session.get(User, test_user)
        save_profile(user, FITS)
        conn = _connection(test_user)
        _txn(test_user, conn, 'GUSTO PAYROLL', 2400.00, date(2026, 8, 15))
        db.session.commit()
        fit = books_fit(user, today=TODAY)
        assert fit['eligible'] is True and fit['reasons'] == []
        assert [f['code'] for f in fit['flags']] == ['payroll']


def test_receipts_count_when_no_bank_is_connected(app, test_user):
    with app.app_context():
        for day in (3, 4, 5):
            db.session.add(Receipt(user_id=test_user, vendor_name='Shop', amount=10, currency='USD',
                                   transaction_date=date(2026, 8, day), processing_status='manual'))
        db.session.commit()
        assert observe(test_user, today=TODAY)['months'][-1]['transactions'] == 3


# --- where the rules are enforced -------------------------------------------------------

@pytest.fixture
def stripe_on(monkeypatch):
    import routes.billing
    monkeypatch.setattr(routes.billing, '_stripe_configured', lambda: True)


def test_books_checkout_asks_first_and_refuses_honestly(app, client, auth_headers, test_user, stripe_on):
    unanswered = client.post('/api/billing/checkout', headers=auth_headers, json={'plan': 'books'})
    assert unanswered.status_code == 403 and unanswered.json['code'] == 'NOT_ELIGIBLE'
    assert unanswered.json['reasons'][0]['code'] == 'not_answered' and unanswered.json['next'] == '/books'

    client.put('/api/account/business-profile', headers=auth_headers, json={**FITS, 'has_employees': True})
    refused = client.post('/api/billing/checkout', headers=auth_headers, json={'plan': 'books'})
    assert refused.status_code == 403 and refused.json['reasons'][0]['code'] == 'employees'

    # Zeno Tax is never gated by Books eligibility.
    tax = client.post('/api/billing/checkout', headers=auth_headers, json={'plan': 'tax'})
    assert tax.json.get('code') != 'NOT_ELIGIBLE'

    client.put('/api/account/business-profile', headers=auth_headers, json=FITS)
    fits = client.post('/api/billing/checkout', headers=auth_headers, json={'plan': 'books'})
    assert fits.json.get('code') != 'NOT_ELIGIBLE'


def test_the_profile_endpoints_answer_honestly(client, auth_headers):
    first = client.get('/api/account/business-profile', headers=auth_headers).json
    assert first['status'] == 'unknown' and first['profile'] is None and len(first['rules']) == 5

    bad = client.put('/api/account/business-profile', headers=auth_headers, json={**FITS, 'country': 'USA'})
    assert bad.status_code == 400 and bad.json['code'] == 'INVALID_PROFILE'

    saved = client.put('/api/account/business-profile', headers=auth_headers, json={**FITS, 'holds_inventory': True})
    assert saved.status_code == 200 and saved.json['status'] == 'not_eligible'
    assert saved.json['profile']['holds_inventory'] is True

    fixed = client.put('/api/account/business-profile', headers=auth_headers, json=FITS)
    assert fixed.json['eligible'] is True


@pytest.fixture
def founder(app, monkeypatch):
    monkeypatch.setenv('ADMIN_EMAILS', FOUNDER)
    with app.app_context():
        user = User(email=FOUNDER, full_name='Founder')
        db.session.add(user)
        db.session.commit()
        return {'id': user.id, 'headers': {'Authorization': f'Bearer {create_access_token(identity=str(user.id))}'}}


def test_a_books_pilot_for_a_business_that_does_not_fit_needs_a_reason(app, test_user, founder):
    reason = 'First real close for a design studio.'
    with app.app_context():
        user = db.session.get(User, test_user)
        with pytest.raises(PilotError) as refused:
            grant_pilot(user, 'books', 30, reason, founder['id'])
        assert refused.value.needs_override is True

        grant = grant_pilot(user, 'books', 30, reason, founder['id'],
                            override_reason='Testing the close on a business with two contractors.')
        assert grant.eligibility_override == 'Testing the close on a business with two contractors.'

        # A Zeno Tax pilot is not a Books question at all.
        other = User(email='tax@studio.dev', full_name='Tax')
        db.session.add(other)
        db.session.commit()
        assert grant_pilot(other, 'tax', 30, reason, founder['id']).eligibility_override is None


def test_a_fitting_business_gets_a_books_pilot_without_an_override(app, test_user, founder):
    with app.app_context():
        user = db.session.get(User, test_user)
        save_profile(user, FITS)
        grant = grant_pilot(user, 'books', 30, 'First real close for a design studio.', founder['id'],
                            override_reason='ignored because it fits')
        assert grant.eligibility_override is None


def test_the_founder_sees_fit_and_is_told_when_an_override_is_needed(app, client, test_user, auth_headers, founder):
    body = {'tier': 'books', 'days': 30, 'reason': 'First real close for a design studio.'}
    refused = client.post(f'/api/admin/users/{test_user}/pilot', headers=founder['headers'], json=body)
    assert refused.status_code == 400 and refused.json['needs_override'] is True

    row = next(u for u in client.get('/api/admin/users?include_test=1', headers=founder['headers']).json['users']
               if u['id'] == str(test_user))
    assert row['books_fit'] == 'unknown'

    client.put('/api/account/business-profile', headers=auth_headers, json=FITS)
    row = next(u for u in client.get('/api/admin/users?include_test=1', headers=founder['headers']).json['users']
               if u['id'] == str(test_user))
    assert row['books_fit'] == 'eligible'
    assert client.post(f'/api/admin/users/{test_user}/pilot', headers=founder['headers'], json=body).status_code == 201


def test_the_reviewer_brief_carries_fit_flags(app, test_user):
    from datetime import timedelta

    from utils.agents.closer import brief

    # The brief reads the last full months before the real today, so the
    # payroll payment goes in last month, whatever today is.
    last_month = (date.today().replace(day=1) - timedelta(days=1)).replace(day=15)
    with app.app_context():
        user = db.session.get(User, test_user)
        save_profile(user, FITS)
        conn = _connection(test_user)
        _txn(test_user, conn, 'ADP PAYROLL', 1800.00, last_month)
        period = ClosePeriod(user_id=test_user, period_start=last_month.replace(day=1),
                             period_end=last_month.replace(day=28))
        db.session.add(period)
        db.session.commit()
        fit = brief(period)['fit']
        assert fit['status'] == 'eligible' and fit['reasons'] == []
        assert [f['code'] for f in fit['flags']] == ['payroll']
