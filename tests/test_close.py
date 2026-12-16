"""The monthly close.

The properties worth protecting, roughly in order of how badly a failure
would hurt:

  * a closed month cannot silently change -- not through a route, not through
    a background job, not through a bulk sync;
  * a month cannot be signed off over a problem nobody fixed;
  * detection is idempotent and never overrides a person's decision;
  * the customer never signs off their own books;
  * reviewer time is measured the same way every time.
"""

import uuid
from datetime import date, datetime, timedelta

import pytest
from flask_jwt_extended import create_access_token

from models import (
    db, BankConnection, BankTransaction, CloseException, ClosePeriod,
    LedgerEvent, Receipt, User,
)
from utils import close
from utils.close import (
    BLOCKING, WARNING, CloseError, PeriodLockedError,
    late_changes, month_bounds, open_period, refresh_exceptions, reopen,
    reviewer_seconds, sign_off, waive_exception,
)
from utils.crypto import encrypt_token

MONTH = (2026, 3)
TODAY = date(2026, 9, 13)
REVIEWER_EMAIL = 'reviewer@zeno.test'


# --- fixtures and builders -------------------------------------------------

@pytest.fixture
def reviewer(app, monkeypatch):
    monkeypatch.setenv('ADMIN_EMAILS', REVIEWER_EMAIL)
    with app.app_context():
        user = User(email=REVIEWER_EMAIL, full_name='Reviewer')
        user.set_password('TestPassword123')
        db.session.add(user)
        db.session.commit()
        token = create_access_token(identity=str(user.id))
        return {'id': user.id, 'headers': {'Authorization': f'Bearer {token}'}}


@pytest.fixture
def books_user(app, test_user):
    with app.app_context():
        user = db.session.get(User, test_user)
        user.subscription_status = 'active'
        user.plan_tier = 'books'
        db.session.commit()
    return test_user


def _receipt(app, user_id, **overrides):
    fields = dict(
        vendor_name='Adobe', amount=54.99, category='Software & Subscriptions',
        transaction_date=date(2026, 3, 10), currency='USD',
        processing_status=Receipt.STATUS_MANUAL, is_verified=True,
    )
    fields.update(overrides)
    with app.app_context():
        receipt = Receipt(user_id=user_id, **fields)
        db.session.add(receipt)
        db.session.commit()
        return receipt.id


def _connection(app, user_id):
    with app.app_context():
        conn = BankConnection(
            user_id=user_id, provider='plaid', external_item_id=f'item-{uuid.uuid4()}',
            access_token_encrypted=encrypt_token('t'), institution_name='Bank',
        )
        db.session.add(conn)
        db.session.commit()
        return conn.id


def _txn(app, user_id, conn_id, amount, when=date(2026, 3, 12), **overrides):
    fields = dict(name='CHARGE', match_status='unmatched')
    fields.update(overrides)
    with app.app_context():
        txn = BankTransaction(
            user_id=user_id, connection_id=conn_id, provider='plaid',
            external_transaction_id=f'txn-{uuid.uuid4()}',
            amount=amount, date=when, **fields,
        )
        db.session.add(txn)
        db.session.commit()
        return txn.id


def _open(app, user_id):
    with app.app_context():
        return open_period(user_id, *MONTH, today=TODAY).id


def _close_clean_month(app, user_id):
    period_id = _open(app, user_id)
    with app.app_context():
        sign_off(db.session.get(ClosePeriod, period_id), uuid.uuid4(), today=TODAY)
    return period_id


def _exceptions(app, period_id, status=None):
    with app.app_context():
        query = db.session.get(ClosePeriod, period_id).exceptions
        if status:
            query = query.filter_by(status=status)
        return [(e.kind, e.severity, e.status) for e in query.all()]


def _kinds(app, period_id, status=None):
    return sorted(kind for kind, _, _ in _exceptions(app, period_id, status))


# --- periods ---------------------------------------------------------------

def test_month_bounds_know_how_long_months_are():
    assert month_bounds(2026, 2) == (date(2026, 2, 1), date(2026, 2, 28))
    assert month_bounds(2028, 2) == (date(2028, 2, 1), date(2028, 2, 29))
    assert month_bounds(2026, 12) == (date(2026, 12, 1), date(2026, 12, 31))
    with pytest.raises(CloseError):
        month_bounds(2026, 13)


def test_a_future_month_cannot_be_opened(app, test_user):
    """An empty future period that later fills up would look deceptively clean."""
    with app.app_context():
        with pytest.raises(CloseError, match='not started'):
            open_period(test_user, 2026, 3, today=date(2026, 1, 15))


def test_opening_the_same_month_twice_returns_one_close(app, test_user):
    first = _open(app, test_user)
    second = _open(app, test_user)
    assert first == second
    with app.app_context():
        assert ClosePeriod.query.filter_by(user_id=test_user).count() == 1


# --- detection -------------------------------------------------------------

def test_a_clean_month_has_nothing_to_do(app, test_user):
    _receipt(app, test_user)
    period_id = _open(app, test_user)
    assert _exceptions(app, period_id) == []


def test_every_kind_of_problem_is_detected_at_the_right_severity(app, test_user):
    conn = _connection(app, test_user)
    _receipt(app, test_user, processing_status=Receipt.STATUS_PENDING, category=None)
    _receipt(app, test_user, processing_status=Receipt.STATUS_FAILED)
    _receipt(app, test_user, amount=None)
    _receipt(app, test_user, category=None)
    _receipt(app, test_user, category='Other')
    _receipt(app, test_user, processing_status=Receipt.STATUS_COMPLETE,
             extraction_confidence=0.5, is_verified=False)
    _receipt(app, test_user, transaction_date=None,
             created_at=datetime(2026, 3, 20, 12, 0))
    _txn(app, test_user, conn, 120.00)
    _txn(app, test_user, conn, 20.00)
    _txn(app, test_user, conn, -1500.00, flow_type='income',
         flow_confidence=0.4, flow_source='rule')

    period_id = _open(app, test_user)
    found = {kind: severity for kind, severity, _ in _exceptions(app, period_id)}

    assert found == {
        'still_reading': BLOCKING,
        'unreadable': BLOCKING,
        'missing_amount': BLOCKING,
        'uncategorized': BLOCKING,
        'vague_category': WARNING,
        'low_confidence': WARNING,
        'missing_date': BLOCKING,
        'missing_receipt': BLOCKING,
        'missing_receipt_small': WARNING,
        'unconfirmed_income': BLOCKING,
    }


def test_a_receipt_still_being_read_raises_nothing_else(app, test_user):
    """Nothing about it can be trusted yet, so it should not generate a pile
    of secondary complaints that all vanish once reading finishes."""
    _receipt(app, test_user, processing_status=Receipt.STATUS_PENDING,
             category=None, amount=None)
    assert _kinds(app, _open(app, test_user)) == ['still_reading']


def test_the_receipt_threshold_follows_the_75_dollar_rule(app, test_user):
    conn = _connection(app, test_user)
    _txn(app, test_user, conn, 74.99)
    _txn(app, test_user, conn, 75.00)
    assert _kinds(app, _open(app, test_user)) == ['missing_receipt', 'missing_receipt_small']


@pytest.mark.parametrize('status', ['matched', 'dismissed'])
def test_a_matched_or_dismissed_charge_needs_no_receipt(app, test_user, status):
    conn = _connection(app, test_user)
    _txn(app, test_user, conn, 300.00, match_status=status)
    assert _exceptions(app, _open(app, test_user)) == []


def test_a_deposit_the_customer_classified_is_not_questioned(app, test_user):
    conn = _connection(app, test_user)
    _txn(app, test_user, conn, -2000.00, flow_type='income',
         flow_confidence=1.0, flow_source='user')
    assert _exceptions(app, _open(app, test_user)) == []


def test_other_months_do_not_leak_in(app, test_user):
    _receipt(app, test_user, category=None, transaction_date=date(2026, 4, 2))
    assert _exceptions(app, _open(app, test_user)) == []


# --- refresh: idempotent, and it respects people ---------------------------

def test_refresh_is_idempotent(app, test_user):
    _receipt(app, test_user, category=None)
    period_id = _open(app, test_user)
    with app.app_context():
        period = db.session.get(ClosePeriod, period_id)
        for _ in range(3):
            refresh_exceptions(period)
        assert period.exceptions.count() == 1


def test_fixing_the_data_resolves_the_exception(app, test_user):
    receipt_id = _receipt(app, test_user, category=None)
    period_id = _open(app, test_user)

    with app.app_context():
        db.session.get(Receipt, receipt_id).category = 'Travel'
        db.session.commit()
        refresh_exceptions(db.session.get(ClosePeriod, period_id))
        row = db.session.get(ClosePeriod, period_id).exceptions.one()

    assert row.status == CloseException.STATUS_RESOLVED
    assert row.resolved_by == 'close-detector'


def test_a_problem_that_comes_back_is_reopened(app, test_user):
    receipt_id = _receipt(app, test_user, category=None)
    period_id = _open(app, test_user)

    with app.app_context():
        receipt = db.session.get(Receipt, receipt_id)
        receipt.category = 'Travel'
        db.session.commit()
        refresh_exceptions(db.session.get(ClosePeriod, period_id))
        receipt.category = None
        db.session.commit()
        refresh_exceptions(db.session.get(ClosePeriod, period_id))
        row = db.session.get(ClosePeriod, period_id).exceptions.one()

    assert row.status == CloseException.STATUS_OPEN
    assert row.resolved_by is None


def test_a_waiver_survives_refresh_even_while_the_problem_persists(app, test_user):
    """A person decided. Detection re-running must not undo a judgment."""
    conn = _connection(app, test_user)
    _txn(app, test_user, conn, 180.00)
    period_id = _open(app, test_user)

    with app.app_context():
        row = db.session.get(ClosePeriod, period_id).exceptions.one()
        waive_exception(row, uuid.uuid4(), 'Receipt lost; bank statement is the evidence.')
        refresh_exceptions(db.session.get(ClosePeriod, period_id))
        assert db.session.get(ClosePeriod, period_id).exceptions.one().status == \
            CloseException.STATUS_WAIVED


# --- waivers ---------------------------------------------------------------

@pytest.mark.parametrize('note', [None, '', '   ', 'ok', 'fine lol'])
def test_a_waiver_needs_a_real_reason(app, test_user, note):
    """A waiver is read later by an accountant or an auditor."""
    _receipt(app, test_user, category=None)
    period_id = _open(app, test_user)
    with app.app_context():
        row = db.session.get(ClosePeriod, period_id).exceptions.one()
        with pytest.raises(CloseError, match='why'):
            waive_exception(row, uuid.uuid4(), note)


def test_there_is_no_manual_resolve(app):
    """The button that would let a month close over a problem nobody fixed."""
    assert not hasattr(close, 'resolve_exception')
    assert not hasattr(close, 'mark_resolved')


def test_only_an_open_exception_can_be_waived(app, test_user):
    receipt_id = _receipt(app, test_user, category=None)
    period_id = _open(app, test_user)
    with app.app_context():
        db.session.get(Receipt, receipt_id).category = 'Travel'
        db.session.commit()
        refresh_exceptions(db.session.get(ClosePeriod, period_id))
        row = db.session.get(ClosePeriod, period_id).exceptions.one()
        with pytest.raises(CloseError, match='open'):
            waive_exception(row, uuid.uuid4(), 'Accepting this one as it is.')


# --- sign-off --------------------------------------------------------------

def test_sign_off_refuses_while_anything_blocking_is_open(app, test_user):
    _receipt(app, test_user, category=None)
    period_id = _open(app, test_user)
    with app.app_context():
        with pytest.raises(CloseError, match='1 blocking item'):
            sign_off(db.session.get(ClosePeriod, period_id), uuid.uuid4(), today=TODAY)


def test_a_month_cannot_close_before_it_ends(app, test_user):
    """Transactions can still arrive for a month that is not over."""
    _receipt(app, test_user)
    period_id = _open(app, test_user)
    with app.app_context():
        with pytest.raises(CloseError, match='after it ends'):
            sign_off(db.session.get(ClosePeriod, period_id), uuid.uuid4(),
                     today=date(2026, 3, 31))


def test_open_warnings_do_not_block_but_are_recorded(app, test_user):
    _receipt(app, test_user, category='Other')
    period_id = _close_clean_month(app, test_user)
    with app.app_context():
        snapshot = db.session.get(ClosePeriod, period_id).snapshot
    assert snapshot['warnings_accepted'] == 1


def test_sign_off_freezes_the_numbers(app, test_user):
    conn = _connection(app, test_user)
    _receipt(app, test_user, amount=100.00, category='Software & Subscriptions')
    _receipt(app, test_user, amount=80.00, category='Meals & Entertainment')
    _txn(app, test_user, conn, -2400.00, flow_type='income',
         flow_confidence=1.0, flow_source='user')
    _txn(app, test_user, conn, 100.00, match_status='matched')

    period_id = _close_clean_month(app, test_user)
    with app.app_context():
        period = db.session.get(ClosePeriod, period_id)

    assert period.status == ClosePeriod.STATUS_CLOSED
    assert period.closed_at is not None
    assert period.snapshot['income'] == 2400.00
    assert period.snapshot['expenses'] == 180.00
    assert period.snapshot['potential_deductions'] == 140.00   # meals at 50%
    assert period.snapshot['receipt_count'] == 2
    assert period.snapshot['transaction_count'] == 2


def test_a_waived_blocker_allows_sign_off_and_is_counted(app, test_user):
    conn = _connection(app, test_user)
    _txn(app, test_user, conn, 180.00)
    period_id = _open(app, test_user)

    with app.app_context():
        period = db.session.get(ClosePeriod, period_id)
        waive_exception(period.exceptions.one(), uuid.uuid4(),
                        'Receipt lost; the bank statement is the evidence.')
        sign_off(period, uuid.uuid4(), today=TODAY)
        assert period.snapshot['exceptions_waived'] == 1


def test_a_month_cannot_be_closed_twice(app, test_user):
    _receipt(app, test_user)
    period_id = _close_clean_month(app, test_user)
    with app.app_context():
        with pytest.raises(CloseError, match='already closed'):
            sign_off(db.session.get(ClosePeriod, period_id), uuid.uuid4(), today=TODAY)


# --- the lock --------------------------------------------------------------

def test_a_closed_month_cannot_be_edited(app, test_user):
    """The property the whole close exists for."""
    receipt_id = _receipt(app, test_user)
    _close_clean_month(app, test_user)

    with app.app_context():
        db.session.get(Receipt, receipt_id).category = 'Travel'
        with pytest.raises(PeriodLockedError, match='March 2026 is closed'):
            db.session.commit()
        db.session.rollback()
        assert db.session.get(Receipt, receipt_id).category == 'Software & Subscriptions'


def test_a_closed_month_cannot_lose_a_transaction(app, test_user):
    receipt_id = _receipt(app, test_user)
    _close_clean_month(app, test_user)

    with app.app_context():
        db.session.get(Receipt, receipt_id).is_deleted = True
        with pytest.raises(PeriodLockedError):
            db.session.commit()
        db.session.rollback()


def test_moving_a_transaction_out_of_a_closed_month_is_refused(app, test_user):
    """Changing the date is changing the month that was reviewed."""
    receipt_id = _receipt(app, test_user)
    _close_clean_month(app, test_user)

    with app.app_context():
        db.session.get(Receipt, receipt_id).transaction_date = date(2026, 4, 1)
        with pytest.raises(PeriodLockedError):
            db.session.commit()
        db.session.rollback()


def test_a_bank_transaction_in_a_closed_month_is_locked(app, test_user):
    conn = _connection(app, test_user)
    txn_id = _txn(app, test_user, conn, 50.00, match_status='matched')
    _close_clean_month(app, test_user)

    with app.app_context():
        db.session.get(BankTransaction, txn_id).match_status = 'unmatched'
        with pytest.raises(PeriodLockedError):
            db.session.commit()
        db.session.rollback()


def test_a_late_document_still_lands_and_is_reported(app, test_user):
    """Refusing it would throw away a customer's evidence. Instead the closed
    month reports that it changed after sign-off."""
    _receipt(app, test_user)
    period_id = _close_clean_month(app, test_user)

    late = _receipt(app, test_user, vendor_name='Forgotten Invoice', amount=40.00)
    assert late is not None

    with app.app_context():
        assert late_changes(db.session.get(ClosePeriod, period_id)) >= 1


def test_the_next_month_is_not_locked_by_a_closed_one(app, test_user):
    _receipt(app, test_user)
    april = _receipt(app, test_user, transaction_date=date(2026, 4, 3))
    _close_clean_month(app, test_user)

    with app.app_context():
        db.session.get(Receipt, april).category = 'Travel'
        db.session.commit()
        assert db.session.get(Receipt, april).category == 'Travel'


def test_classification_steps_around_a_closed_month(app, test_user):
    """Regression guard. The classifier rewrites transactions in bulk; after a
    close it must skip the closed month rather than trip the lock and fail the
    whole run for every open month too."""
    from utils.income import classify_user_transactions

    conn = _connection(app, test_user)
    closed_txn = _txn(app, test_user, conn, 60.00, match_status='matched')
    open_txn = _txn(app, test_user, conn, 60.00, match_status='matched',
                    when=date(2026, 4, 3))
    _close_clean_month(app, test_user)

    with app.app_context():
        classify_user_transactions(test_user)          # must not raise
        assert db.session.get(BankTransaction, closed_txn).flow_type is None
        assert db.session.get(BankTransaction, open_txn).flow_type == 'expense'


def test_a_bank_retraction_cannot_delete_a_closed_month_transaction(app, test_user, monkeypatch):
    """Regression guard. The sync used a bulk query-level DELETE, which never
    reaches the flush hook -- the one path that could silently remove a
    transaction a reviewer had already closed on."""
    from unittest.mock import patch

    from routes.bank import _sync_connection
    from utils.bank_providers import SyncResult

    conn_id = _connection(app, test_user)
    with app.app_context():
        closed = db.session.get(BankTransaction, _txn(
            app, test_user, conn_id, 50.00, match_status='matched'))
        closed_ext = closed.external_transaction_id
        opened = db.session.get(BankTransaction, _txn(
            app, test_user, conn_id, 50.00, when=date(2026, 4, 5)))
        opened_ext = opened.external_transaction_id

    _close_clean_month(app, test_user)

    with app.app_context():
        conn = db.session.get(BankConnection, conn_id)
        result = SyncResult(added=[], removed=[closed_ext, opened_ext], cursor='c2')
        with patch('utils.bank_providers.PlaidProvider.sync', return_value=result), \
             patch('routes.bank.decrypt_token', return_value='t'):
            _sync_connection(conn)

        assert BankTransaction.query.filter_by(external_transaction_id=closed_ext).count() == 1
        assert BankTransaction.query.filter_by(external_transaction_id=opened_ext).count() == 0


# --- reopening -------------------------------------------------------------

@pytest.mark.parametrize('reason', [None, '', 'oops'])
def test_reopening_needs_a_reason(app, test_user, reason):
    _receipt(app, test_user)
    period_id = _close_clean_month(app, test_user)
    with app.app_context():
        with pytest.raises(CloseError, match='why'):
            reopen(db.session.get(ClosePeriod, period_id), uuid.uuid4(), reason)


def test_reopening_unlocks_the_month_and_is_counted(app, test_user):
    receipt_id = _receipt(app, test_user)
    period_id = _close_clean_month(app, test_user)

    with app.app_context():
        period = db.session.get(ClosePeriod, period_id)
        reopen(period, uuid.uuid4(), 'Client found a duplicate charge from March.')
        assert period.status == ClosePeriod.STATUS_OPEN
        assert period.reopened_count == 1

        db.session.get(Receipt, receipt_id).category = 'Travel'
        db.session.commit()


# --- the record, and the company's number ---------------------------------

def test_the_close_is_on_the_record(app, test_user):
    _receipt(app, test_user)
    period_id = _close_clean_month(app, test_user)
    with app.app_context():
        closed = LedgerEvent.query.filter_by(
            subject_type='close_period', subject_id=period_id,
            field='status', new_value='closed',
        ).one()
    assert closed.actor_kind == 'reviewer'


def test_reviewer_time_caps_breaks(app, test_user):
    """Gaps longer than the idle cutoff count as a break, not as work."""
    period_id = _open(app, test_user)
    start = datetime(2026, 4, 2, 10, 0, 0)

    with app.app_context():
        for offset in (0, 60, 60 + 2000):      # 1 minute, then a 33-minute break
            db.session.add(LedgerEvent(
                user_id=test_user, subject_type='close_period', subject_id=period_id,
                action='changed', field='status', actor_kind='reviewer',
                occurred_at=start + timedelta(seconds=offset),
            ))
        db.session.commit()
        seconds = reviewer_seconds(db.session.get(ClosePeriod, period_id))

    # 60s gap + a break capped at 300s, plus 30s for each of three actions.
    assert seconds == 60 + close.IDLE_CUTOFF_SECONDS + 3 * close.SECONDS_PER_ACTION


def test_one_click_that_writes_many_events_counts_once(app, test_user):
    period_id = _open(app, test_user)
    at = datetime(2026, 4, 2, 10, 0, 0)

    with app.app_context():
        for field in ('status', 'closed_at', 'closed_by', 'snapshot'):
            db.session.add(LedgerEvent(
                user_id=test_user, subject_type='close_period', subject_id=period_id,
                action='changed', field=field, actor_kind='reviewer', occurred_at=at,
            ))
        db.session.commit()
        assert reviewer_seconds(db.session.get(ClosePeriod, period_id)) == \
            close.SECONDS_PER_ACTION


def test_system_activity_is_not_reviewer_time(app, test_user):
    _receipt(app, test_user, category=None)
    period_id = _open(app, test_user)           # detection writes system events
    with app.app_context():
        assert reviewer_seconds(db.session.get(ClosePeriod, period_id)) == 0


# --- over HTTP ------------------------------------------------------------

def test_the_close_is_a_books_feature(client, auth_headers, test_user):
    resp = client.post('/api/close/periods', json={'year': 2026, 'month': 3},
                       headers=auth_headers)
    assert resp.status_code == 403
    assert resp.get_json()['required_tier'] == 'books'


def test_a_books_customer_can_open_and_see_their_month(app, client, auth_headers, books_user):
    _receipt(app, books_user, category=None)
    resp = client.post('/api/close/periods', json={'year': 2026, 'month': 3},
                       headers=auth_headers)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body['blocking_open'] == 1
    assert body['exceptions'][0]['kind'] == 'uncategorized'
    assert body['ready_to_close'] is False


def test_a_customer_cannot_sign_off_their_own_books(app, client, auth_headers, books_user):
    _receipt(app, books_user)
    period_id = _open(app, books_user)
    resp = client.post(f'/api/close/periods/{period_id}/sign-off', headers=auth_headers)
    assert resp.status_code == 403
    assert resp.get_json()['code'] == 'REVIEWER_ONLY'


def test_a_reviewer_can_open_and_sign_off_a_customers_month(app, client, books_user, reviewer):
    _receipt(app, books_user)
    opened = client.post('/api/close/periods',
                         json={'year': 2026, 'month': 3, 'user_id': str(books_user)},
                         headers=reviewer['headers'])
    assert opened.status_code == 200
    period_id = opened.get_json()['id']

    signed = client.post(f'/api/close/periods/{period_id}/sign-off',
                         headers=reviewer['headers'])
    assert signed.status_code == 200
    assert signed.get_json()['status'] == 'closed'


def test_sign_off_over_an_open_blocker_is_refused_with_a_reason(app, client, books_user, reviewer):
    _receipt(app, books_user, category=None)
    period_id = _open(app, books_user)
    resp = client.post(f'/api/close/periods/{period_id}/sign-off', headers=reviewer['headers'])
    assert resp.status_code == 400
    assert 'blocking' in resp.get_json()['message']


def test_editing_a_receipt_in_a_closed_month_returns_409(app, client, auth_headers, books_user):
    receipt_id = _receipt(app, books_user)
    _close_clean_month(app, books_user)

    resp = client.put(f'/api/receipts/{receipt_id}', json={'category': 'Travel'},
                      headers=auth_headers)
    assert resp.status_code == 409
    assert resp.get_json()['code'] == 'PERIOD_CLOSED'


def test_deleting_a_receipt_in_a_closed_month_returns_409(app, client, auth_headers, books_user):
    receipt_id = _receipt(app, books_user)
    _close_clean_month(app, books_user)
    resp = client.delete(f'/api/receipts/{receipt_id}', headers=auth_headers)
    assert resp.status_code == 409


def test_a_waiver_over_http_is_reviewer_only(app, client, auth_headers, books_user, reviewer):
    conn = _connection(app, books_user)
    _txn(app, books_user, conn, 200.00)
    period_id = _open(app, books_user)
    with app.app_context():
        exception_id = db.session.get(ClosePeriod, period_id).exceptions.one().id

    note = {'note': 'Receipt lost; the bank statement is the evidence.'}
    assert client.post(f'/api/close/exceptions/{exception_id}/waive',
                       json=note, headers=auth_headers).status_code == 403
    assert client.post(f'/api/close/exceptions/{exception_id}/waive',
                       json=note, headers=reviewer['headers']).status_code == 200


def test_the_review_queue_is_reviewer_only_and_oldest_first(app, client, auth_headers,
                                                            books_user, reviewer):
    _receipt(app, books_user)
    period_id = _open(app, books_user)
    client.post(f'/api/close/periods/{period_id}/submit', headers=auth_headers)

    assert client.get('/api/close/review-queue', headers=auth_headers).status_code == 403

    queue = client.get('/api/close/review-queue', headers=reviewer['headers']).get_json()['queue']
    assert [row['id'] for row in queue] == [str(period_id)]
    assert queue[0]['status'] == 'in_review'


def test_a_customer_cannot_see_another_customers_month(app, client, auth_headers, books_user):
    """Reported as not found, never forbidden: the API must not confirm that
    someone else's month exists."""
    with app.app_context():
        other = User(email='someone-else@example.com', full_name='Other')
        other.set_password('TestPassword123')
        db.session.add(other)
        db.session.commit()
        other_id = other.id

    theirs = _open(app, other_id)
    assert client.get(f'/api/close/periods/{theirs}', headers=auth_headers).status_code == 404


def test_matching_steps_around_a_closed_month(app, test_user):
    """Regression guard, same shape as the classifier's. An unmatched charge
    left in a closed month (waived as lost) must not be re-matched by a later
    run -- and the run must still match everything in open months."""
    from utils.transaction_matcher import match_user_transactions

    conn = _connection(app, test_user)
    closed_txn = _txn(app, test_user, conn, 54.99, name='ADOBE')
    open_txn = _txn(app, test_user, conn, 54.99, name='ADOBE', when=date(2026, 4, 10))

    # Under $75, so the missing receipt is a warning and does not block sign-off.
    _close_clean_month(app, test_user)

    # Receipts that would match both charges, one per month.
    _receipt(app, test_user, vendor_name='Adobe', amount=54.99,
             transaction_date=date(2026, 3, 12))
    _receipt(app, test_user, vendor_name='Adobe', amount=54.99,
             transaction_date=date(2026, 4, 10))

    with app.app_context():
        match_user_transactions(test_user)                  # must not raise
        assert db.session.get(BankTransaction, closed_txn).match_status == 'unmatched'
        assert db.session.get(BankTransaction, open_txn).match_status == 'matched'
