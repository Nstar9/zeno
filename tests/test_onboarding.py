"""The onboarding checklist.

It exists because every feature worked and nothing walked anyone to the value.
The properties worth protecting are honesty ones: never claim a step is done
when the dashboard would be empty, and never invent a headline number.
"""

from datetime import date

import pytest

from models import db, BankConnection, BankTransaction, Receipt, User
from utils.crypto import encrypt_token
from utils.income import classify_user_transactions
from utils.onboarding import get_status


@pytest.fixture
def user(app, test_user):
    with app.app_context():
        return db.session.get(User, test_user)


def _receipt(app, user_id, amount=600.0, status=Receipt.STATUS_COMPLETE, category='Software & Subscriptions'):
    with app.app_context():
        db.session.add(Receipt(
            user_id=user_id, vendor_name='Adobe', amount=amount, category=category,
            transaction_date=date(2026, 4, 1), processing_status=status,
            image_url=f'{user_id}/x.jpg', currency='USD',
        ))
        db.session.commit()


def _income(app, user_id, amount=-9000.0):
    with app.app_context():
        conn = BankConnection(
            user_id=user_id, provider='plaid', external_item_id=f'i-{user_id}',
            access_token_encrypted=encrypt_token('t'), institution_name='Bank',
        )
        db.session.add(conn)
        db.session.commit()
        db.session.add(BankTransaction(
            user_id=user_id, connection_id=conn.id, provider='plaid',
            external_transaction_id=f'in-{user_id}', name='STRIPE TRANSFER',
            amount=amount, date=date(2026, 5, 1),
        ))
        db.session.commit()
        classify_user_transactions(user_id)


def _status(app, test_user):
    with app.app_context():
        return get_status(db.session.get(User, test_user), 2026)


# --- a brand-new account ---------------------------------------------------

def test_a_new_account_has_everything_still_to_do(app, test_user):
    s = _status(app, test_user)
    assert s['complete'] is False
    assert s['completed_steps'] == 0
    assert [step['done'] for step in s['steps']] == [False, False, False]


def test_a_new_account_gets_no_invented_headline(app, test_user):
    """An empty account has nothing true to say, so it says nothing rather
    than a fabricated milestone."""
    assert _status(app, test_user)['headline'] is None


def test_later_steps_say_what_they_are_waiting_for(app, test_user):
    s = _status(app, test_user)
    deductions = next(x for x in s['steps'] if x['id'] == 'see_deductions')
    assert deductions['blocked_on'] == 'add_spending'


# --- progress --------------------------------------------------------------

def test_adding_a_receipt_completes_the_first_step(app, test_user):
    _receipt(app, test_user)
    s = _status(app, test_user)
    assert s['steps'][0]['done'] is True
    assert s['receipt_count'] == 1


def test_importing_transactions_also_completes_it(app, test_user):
    """The step is an outcome, not a button. Someone who imported a statement
    has finished it by a different route."""
    _income(app, test_user)
    assert _status(app, test_user)['steps'][0]['done'] is True


def test_deductions_complete_the_second_step_and_give_a_headline(app, test_user):
    _receipt(app, test_user, amount=600.0)
    s = _status(app, test_user)

    assert s['steps'][1]['done'] is True
    assert s['potential_deductions'] == 600.0
    assert s['headline']['kind'] == 'deductions'
    assert s['headline']['amount'] == 600.0


def test_a_receipt_still_being_read_is_shown_as_busy_not_stuck(app, test_user):
    """The in-between state. Without this the step looks broken rather than
    working, which is when people leave."""
    _receipt(app, test_user, status=Receipt.STATUS_PENDING, amount=None)
    s = _status(app, test_user)

    assert s['receipts_reading'] == 1
    assert s['steps'][1]['done'] is False
    assert 'reading' in s['steps'][1]['detail'].lower()
    assert s['headline']['kind'] == 'reading'


def test_income_completes_the_last_step(app, test_user):
    _receipt(app, test_user)
    _income(app, test_user)
    s = _status(app, test_user)

    assert s['business_income'] == 9000.0
    assert s['steps'][2]['done'] is True
    assert s['complete'] is True


# --- honesty about the paywall --------------------------------------------

def test_a_free_user_is_told_the_income_step_needs_a_plan(app, test_user):
    """Stated before they invest time in it, not after."""
    s = _status(app, test_user)
    assert s['steps'][2]['requires_plan'] == 'tax'
    assert s['is_paid'] is False


def test_a_paid_user_sees_no_plan_requirement(app, test_user, paid_user):
    s = _status(app, test_user)
    assert s['steps'][2]['requires_plan'] is None
    assert s['is_paid'] is True


def test_the_headline_becomes_the_set_aside_for_a_paid_user(app, test_user, paid_user):
    _receipt(app, test_user, amount=1000.0)
    _income(app, test_user, amount=-11000.0)
    s = _status(app, test_user)

    assert s['headline']['kind'] == 'set_aside'
    assert s['headline']['amount'] == 3000.0     # (11000 - 1000) * 0.30


def test_a_free_user_with_income_still_sees_deductions_not_a_set_aside(app, test_user):
    """The set-aside is the paid outcome; showing it free would give away the
    thing they would be paying for."""
    _receipt(app, test_user, amount=1000.0)
    _income(app, test_user, amount=-11000.0)
    assert _status(app, test_user)['headline']['kind'] == 'deductions'


# --- state is derived, not stored -----------------------------------------

def test_deleting_the_data_reopens_the_step(app, test_user):
    """The reason there is no completed flag: a stored one would still say
    done while the dashboard sat empty."""
    _receipt(app, test_user)
    assert _status(app, test_user)['steps'][0]['done'] is True

    with app.app_context():
        for receipt in Receipt.query.filter_by(user_id=test_user).all():
            receipt.is_deleted = True
        db.session.commit()

    assert _status(app, test_user)['steps'][0]['done'] is False


def test_no_stored_onboarding_flag_exists(app):
    """A regression guard on the design decision."""
    columns = {c.name for c in User.__table__.columns}
    for forbidden in ('onboarding_completed', 'onboarded', 'onboarding_step'):
        assert forbidden not in columns


# --- the endpoint ----------------------------------------------------------

def test_the_endpoint_is_free_for_every_plan(client, auth_headers, test_user):
    """It is how someone decides whether Zeno is worth paying for."""
    resp = client.get('/api/stats/onboarding', headers=auth_headers)
    assert resp.status_code == 200
    assert resp.get_json()['total_steps'] == 3


def test_the_endpoint_requires_a_login(client):
    assert client.get('/api/stats/onboarding').status_code == 401
