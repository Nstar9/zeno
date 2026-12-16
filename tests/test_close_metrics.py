"""Minutes per close.

This is the number the company is run on, so the tests pin down what it
counts: each problem's ending is attributed to exactly one of the customer,
the agent, the rest of Zeno or the reviewer, and a rehearsal on a test account
never becomes the baseline.
"""

import uuid
from datetime import date, datetime

import pytest
from flask_jwt_extended import create_access_token

from models import (
    db, BankConnection, BankTransaction, ClosePeriod, CloseRequest, Receipt, User,
)
from utils.agents.asks import answer_item, sync_request
from utils.agents.closer import auto_file
from utils.close import open_period, refresh_exceptions, reviewer_seconds, sign_off, waive_exception
from utils.close_metrics import (
    ENDINGS, close_metrics, format_close_report, percentile,
)
from utils.crypto import encrypt_token

TODAY = date(2026, 9, 13)
FOUNDER = 'founder@zeno.test'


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
def no_model(monkeypatch):
    from utils.agents import questions
    monkeypatch.setattr(questions, 'call_model', lambda payload, **kwargs: [])


def _customer(app, email):
    with app.app_context():
        user = User(email=email, full_name='Maya', plan_tier='books', subscription_status='active')
        db.session.add(user)
        db.session.commit()
        return user.id


def _receipt(user_id, **overrides):
    fields = dict(vendor_name='Adobe', amount=54.99, category='Software & Subscriptions',
                  transaction_date=date(2026, 3, 10), currency='USD',
                  processing_status=Receipt.STATUS_MANUAL, is_verified=True)
    fields.update(overrides)
    receipt = Receipt(user_id=user_id, **fields)
    db.session.add(receipt)
    db.session.commit()
    return receipt


def _close_a_realistic_march(app, user_id, reviewer_id):
    """One problem ending each way, then a sign-off."""
    with app.app_context():
        for day in (5, 6, 7):
            _receipt(user_id, vendor_name='Adobe', transaction_date=date(2026, 2, day))
        _receipt(user_id, vendor_name='Adobe', category=None)                       # the agent files it
        staples = _receipt(user_id, vendor_name='Staples', category=None)           # the customer answers
        corner = _receipt(user_id, vendor_name='Corner Shop', amount=None)           # fixed in Zeno
        conn = BankConnection(user_id=user_id, provider='plaid', external_item_id=f'item-{uuid.uuid4()}',
                              access_token_encrypted=encrypt_token('t'), institution_name='Bank')
        db.session.add(conn)
        db.session.commit()
        for name, amount in (('AMAZON WEB SERVICES', 186.40), ('UBER TRIP', 23.10)):   # waived; warning left
            db.session.add(BankTransaction(user_id=user_id, connection_id=conn.id, provider='plaid',
                                           external_transaction_id=f'txn-{uuid.uuid4()}', name=name,
                                           amount=amount, date=date(2026, 3, 12), match_status='unmatched'))
        db.session.commit()

        period = open_period(user_id, 2026, 3, today=TODAY)
        auto_file(period)
        refresh_exceptions(period)
        request = sync_request(period)

        staples_item = next(i for i in request.items.all() if i.exception.subject_id == staples.id)
        answer_item(staples_item, {'action': 'category', 'value': 'Office Supplies'}, user_id)

        db.session.get(Receipt, corner.id).amount = 12.00
        db.session.commit()
        refresh_exceptions(period)

        aws = next(e for e in period.exceptions.all() if e.kind == 'missing_receipt')
        waive_exception(aws, reviewer_id, 'Invoice is in the AWS console; bank record is sufficient.')
        sign_off(period, reviewer_id, today=TODAY)
        return period.id


def test_every_problem_in_a_close_ends_exactly_one_way(app, founder):
    customer = _customer(app, 'maya@studio.dev')
    period_id = _close_a_realistic_march(app, customer, founder['id'])

    with app.app_context():
        metrics = close_metrics()
        period = db.session.get(ClosePeriod, period_id)
        expected_minutes = round(reviewer_seconds(period) / 60, 1)
        expected_days = (period.closed_at.date() - date(2026, 3, 31)).days

    row = metrics['closes'][0]
    assert row['customer_email'] == 'maya@studio.dev'
    # open_period detects the uncategorised Adobe receipt before the agent
    # files it, so that problem ends with the agent -- one ending each way.
    assert row['ended'] == {
        'customer_answered': 1, 'agent': 1, 'fixed_in_zeno': 1,
        'accepted_by_reviewer': 1, 'warning_left_open': 1,
    }
    assert row['filed_by_agent'] == 1
    assert row['exceptions'] == sum(row['ended'].values())
    assert (row['asked'], row['answered']) == (4, 1)
    assert row['reviewer_minutes'] == expected_minutes and row['reviewer_minutes'] > 0
    assert row['days_to_close'] == expected_days

    s = metrics['summary']
    assert s['closes'] == 1
    assert s['handled_without_reviewer'] == 0.75
    assert s['customer_answer_rate'] == 0.25
    assert set(s['ended']) == set(ENDINGS)


def test_an_exception_the_agent_fixed_is_credited_to_the_agent(app, founder):
    customer = _customer(app, 'studio@maya.dev')
    with app.app_context():
        for day in (5, 6, 7):
            _receipt(customer, vendor_name='Adobe', transaction_date=date(2026, 2, day))
        _receipt(customer, vendor_name='Adobe', category=None)
        period = open_period(customer, 2026, 3, today=TODAY)   # detected before the agent runs
        auto_file(period)
        refresh_exceptions(period)
        sign_off(period, founder['id'], today=TODAY)

        row = close_metrics()['closes'][0]
        assert row['ended']['agent'] == 1 and row['filed_by_agent'] == 1


def test_rehearsals_on_test_accounts_are_not_the_baseline(app, founder):
    _close_a_realistic_march(app, _customer(app, 'qa@example.com'), founder['id'])
    with app.app_context():
        assert close_metrics()['summary']['closes'] == 0
        assert close_metrics(include_test=True)['summary']['closes'] == 1
        assert format_close_report(close_metrics()) == 'No months have been signed off in this window.'


def test_percentiles_are_values_that_actually_happened():
    assert percentile(list(range(1, 11)), 90) == 9
    assert percentile([7.5], 90) == 7.5
    assert percentile([], 90) is None


def test_the_report_and_the_admin_numbers_agree(app, client, founder, auth_headers):
    _close_a_realistic_march(app, _customer(app, 'maya@studio.dev'), founder['id'])

    assert client.get('/api/admin/closes', headers=auth_headers).status_code == 403
    numbers = client.get('/api/admin/closes?days=3650', headers=founder['headers']).json
    assert numbers['summary']['closes'] == 1

    result = app.test_cli_runner().invoke(args=['close-report', '--days', '3650'])
    assert result.exit_code == 0, result.output
    assert 'Closes signed off: 1' in result.output
    assert 'Handled without the reviewer: 75%' in result.output
    assert f"median {numbers['summary']['median_reviewer_minutes']}" in result.output
