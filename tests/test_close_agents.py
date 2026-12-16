"""The close agents.

What these protect, roughly in order of how badly a failure would hurt:

  * an agent never signs off, never waives, and never applies a guess;
  * the link opens one month of one business and nothing else;
  * a customer is never messaged more than three times a month, or twice for
    the same reminder, and a chase that reached nobody is visible;
  * an answer changes the books only through validated values, attributed to
    the customer, and a refused answer leaves nothing half-applied;
  * a model suggestion is checked before anyone sees it;
  * the reviewer gets the customer's words, not a paraphrase.
"""

import io
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from flask_jwt_extended import create_access_token
from werkzeug.datastructures import FileStorage

from models import (
    db, AgentRun, BankConnection, BankTransaction, CloseException, ClosePeriod,
    CloseRequest, CloseRequestItem, LedgerEvent, Receipt, SentReminder, User,
)
from utils.agents import questions
from utils.agents.asks import (
    RequestGone, allowed_values, answer_item, attach_evidence, request_token,
    stop_reminders, sync_request,
)
from utils.agents.chase import MAX_SENDS, send_request
from utils.agents.closer import run_close_agent, sweep_close_agents
from utils.close import (
    BLOCKING, WARNING, CloseError, detect_exceptions, month_bounds, open_period,
    refresh_exceptions, reviewer_seconds,
)
from utils.crypto import encrypt_token
from utils.messaging import ChannelError, Message, MemoryChannel, WhatsAppChannel, normalize_phone
from utils.tasks import CollectingBackend, reset_queue

MONTH = (2026, 3)
TODAY = date(2026, 9, 13)
# The month's link lives 45 days from when it is made, and answering checks it
# against the real clock, so requests are made 'now', not on a fixed date.
NOW = datetime.utcnow().replace(second=0, microsecond=0)
REVIEWER_EMAIL = 'reviewer@zeno.test'
ORIGINAL_CALL_MODEL = questions.call_model


# --- fixtures ----------------------------------------------------------------

@pytest.fixture(autouse=True)
def no_network_model(monkeypatch):
    """No test reaches a real model. Tests that want answers supply them."""
    monkeypatch.setattr(questions, 'call_model', lambda payload, **kwargs: [])


@pytest.fixture
def channel(app):
    email = MemoryChannel(name='email')
    app._zeno_channels = [email]
    yield email
    del app._zeno_channels


@pytest.fixture
def extractor(monkeypatch):
    result = {'vendor': 'Amazon Web Services', 'amount': 186.40, 'currency': 'USD',
              'date': '2026-03-05', 'category': 'Software & Subscriptions', 'confidence': 0.93}
    import utils.ai_extractor
    monkeypatch.setattr(utils.ai_extractor, 'extract_receipt_data', lambda url: dict(result))
    return result


@pytest.fixture
def collecting(app):
    with app.app_context():
        reset_queue()
        app._zeno_queue = CollectingBackend()
        yield app._zeno_queue
        reset_queue()


@pytest.fixture
def books_user(app, test_user):
    with app.app_context():
        user = db.session.get(User, test_user)
        user.full_name = 'Maya Freelancer'
        user.subscription_status = 'active'
        user.plan_tier = 'books'
        db.session.commit()
    return test_user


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


# --- builders ----------------------------------------------------------------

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
            external_transaction_id=f'txn-{uuid.uuid4()}', amount=amount, date=when, **fields,
        )
        db.session.add(txn)
        db.session.commit()
        return txn.id


def _period(app, user_id):
    with app.app_context():
        return open_period(user_id, *MONTH, today=TODAY).id


def _sync(app, period_id, now=NOW):
    with app.app_context():
        period = db.session.get(ClosePeriod, period_id)
        refresh_exceptions(period)
        request = sync_request(period, now)
        return request.id if request else None


def _item(request, kind):
    return next(i for i in request.items.all() if i.kind == kind)


def _open_request(app, user_id):
    """A month with a missing receipt and an uncategorised expense."""
    conn = _connection(app, user_id)
    _txn(app, user_id, conn, 186.40, name='AMAZON WEB SERVICES')
    _receipt(app, user_id, vendor_name='<b>Staples</b>', category=None)
    period_id = _period(app, user_id)
    return period_id, _sync(app, period_id)


def _token(app, request_id):
    with app.app_context():
        return request_token(db.session.get(CloseRequest, request_id))


def _kinds_for(app, user_id, subject_id):
    with app.app_context():
        start, end = month_bounds(*MONTH)
        return {(d['kind'], d['severity']) for d in detect_exceptions(user_id, start, end)
                if d['subject_id'] == subject_id}


def _h(token):
    return {'X-Request-Token': token}


def _jpeg(name='receipt.jpg'):
    return FileStorage(stream=io.BytesIO(b'jpeg-bytes'), filename=name, content_type='image/jpeg')


# --- detection: evidence that does not match ---------------------------------

def test_a_linked_receipt_within_tolerance_is_fine(app, books_user):
    conn = _connection(app, books_user)
    rid = _receipt(app, books_user, amount=101.00)
    tid = _txn(app, books_user, conn, 100.00, match_status='matched', matched_receipt_id=rid)
    assert _kinds_for(app, books_user, tid) == set()


def test_a_linked_receipt_that_disagrees_is_flagged_by_how_much(app, books_user):
    conn = _connection(app, books_user)
    tip = _txn(app, books_user, conn, 100.00, match_status='matched',
               matched_receipt_id=_receipt(app, books_user, amount=115.00))
    wrong = _txn(app, books_user, conn, 100.00, match_status='matched',
                 matched_receipt_id=_receipt(app, books_user, amount=18.00))
    assert _kinds_for(app, books_user, tip) == {('evidence_mismatch', WARNING)}
    assert _kinds_for(app, books_user, wrong) == {('evidence_mismatch', BLOCKING)}


def test_amounts_in_different_currencies_are_not_compared(app, books_user):
    conn = _connection(app, books_user)
    rid = _receipt(app, books_user, amount=80.00, currency='EUR')
    tid = _txn(app, books_user, conn, 100.00, match_status='matched', matched_receipt_id=rid)
    assert _kinds_for(app, books_user, tid) == set()


def test_a_link_to_a_deleted_receipt_documents_nothing(app, books_user):
    conn = _connection(app, books_user)
    rid = _receipt(app, books_user, amount=100.00, is_deleted=True)
    tid = _txn(app, books_user, conn, 100.00, match_status='matched', matched_receipt_id=rid)
    assert _kinds_for(app, books_user, tid) == {('missing_receipt', BLOCKING)}


# --- the request ---------------------------------------------------------------

def test_a_request_exists_only_when_there_is_something_to_ask(app, books_user):
    _receipt(app, books_user, processing_status=Receipt.STATUS_PENDING, amount=None, category=None)
    period_id = _period(app, books_user)
    assert _sync(app, period_id) is None   # "still reading" fixes itself; nobody is asked


def test_the_request_follows_the_data_and_is_idempotent(app, books_user):
    rid = _receipt(app, books_user, vendor_name='Staples', category=None)
    period_id = _period(app, books_user)
    request_id = _sync(app, period_id)
    assert _sync(app, period_id) == request_id

    with app.app_context():
        request = db.session.get(CloseRequest, request_id)
        assert request.items.count() == 1
        assert request.status == CloseRequest.STATUS_OPEN
        db.session.get(Receipt, rid).category = 'Office Supplies'   # fixed elsewhere in Zeno
        db.session.commit()

    _sync(app, period_id)
    with app.app_context():
        request = db.session.get(CloseRequest, request_id)
        assert request.items.one().status == CloseRequestItem.STATUS_SETTLED
        assert request.status == CloseRequest.STATUS_SATISFIED
        assert request.satisfied_at is not None
        db.session.get(Receipt, rid).category = None                # and broken again
        db.session.commit()

    _sync(app, period_id)
    with app.app_context():
        request = db.session.get(CloseRequest, request_id)
        assert request.items.count() == 1
        assert request.items.one().status == CloseRequestItem.STATUS_OPEN
        assert request.status == CloseRequest.STATUS_OPEN
        assert request.satisfied_at is None


def test_a_closed_or_expired_request_takes_no_answers(app, books_user):
    period_id, request_id = _open_request(app, books_user)
    with app.app_context():
        request = db.session.get(CloseRequest, request_id)
        request.expires_at = datetime.utcnow() - timedelta(minutes=1)
        db.session.commit()
        with pytest.raises(RequestGone):
            answer_item(_item(request, 'uncategorized'),
                        {'action': 'category', 'value': 'Office Supplies'}, books_user)

        request.expires_at = datetime.utcnow() + timedelta(days=1)
        db.session.get(ClosePeriod, period_id).status = ClosePeriod.STATUS_CLOSED
        db.session.commit()
        with pytest.raises(RequestGone):
            answer_item(_item(request, 'uncategorized'),
                        {'action': 'category', 'value': 'Office Supplies'}, books_user)


# --- answers -------------------------------------------------------------------

def test_a_category_answer_fixes_the_receipt_on_the_customers_record(app, books_user):
    rid = _receipt(app, books_user, vendor_name='Staples', category=None)
    request_id = _sync(app, _period(app, books_user))
    with app.app_context():
        request = db.session.get(CloseRequest, request_id)
        item = _item(request, 'uncategorized')
        with pytest.raises(CloseError):
            answer_item(item, {'action': 'category', 'value': 'Crypto'}, books_user)

        answer_item(item, {'action': 'category', 'value': 'Office Supplies'}, books_user)

        assert db.session.get(Receipt, rid).category == 'Office Supplies'
        assert item.status == CloseRequestItem.STATUS_SETTLED
        assert item.exception.status == CloseException.STATUS_RESOLVED
        assert request.status == CloseRequest.STATUS_SATISFIED
        event = LedgerEvent.query.filter_by(subject_id=rid, field='category').order_by(
            LedgerEvent.occurred_at.desc()).first()
        assert event.actor_kind == 'customer'
        assert event.actor_id == str(books_user)
        assert event.detail['via'] == 'close_request'


def test_other_is_not_offered_again_for_something_filed_as_other(app, books_user):
    _receipt(app, books_user, category='Other')
    request_id = _sync(app, _period(app, books_user))
    with app.app_context():
        item = _item(db.session.get(CloseRequest, request_id), 'vague_category')
        assert 'Other' not in allowed_values(item.kind)
        with pytest.raises(CloseError):
            answer_item(item, {'action': 'category', 'value': 'Other'}, books_user)


def test_an_income_answer_is_the_customers_final_word(app, books_user):
    conn = _connection(app, books_user)
    tid = _txn(app, books_user, conn, -1500.00, name='DEPOSIT 88214',
               flow_type='income', flow_confidence=0.4, flow_source='rule')
    request_id = _sync(app, _period(app, books_user))
    with app.app_context():
        item = _item(db.session.get(CloseRequest, request_id), 'unconfirmed_income')
        answer_item(item, {'action': 'flow', 'value': 'transfer'}, books_user)
        txn = db.session.get(BankTransaction, tid)
        assert (txn.flow_type, txn.flow_source) == ('transfer', 'user')
        assert item.status == CloseRequestItem.STATUS_SETTLED


def test_an_explanation_goes_on_record_but_settles_nothing(app, books_user):
    conn = _connection(app, books_user)
    _txn(app, books_user, conn, 23.10, name='UBER TRIP')
    request_id = _sync(app, _period(app, books_user))
    with app.app_context():
        item = _item(db.session.get(CloseRequest, request_id), 'missing_receipt_small')
        with pytest.raises(CloseError):
            answer_item(item, {'action': 'explain', 'note': 'cash'}, books_user)

        answer_item(item, {'action': 'explain',
                           'note': '  Taxi to client,   card 4111 1111 1111 1111 '}, books_user)

        assert item.status == CloseRequestItem.STATUS_ANSWERED
        assert item.exception.status == CloseException.STATUS_OPEN   # a reviewer decides
        assert '4111 1111 1111 1111' not in item.response['note']
        assert item.response['note'].startswith('Taxi to client, card')


def test_typed_details_are_checked_before_any_of_them_touch_the_books(app, books_user):
    rid = _receipt(app, books_user, amount=None, vendor_name='Corner Shop')
    request_id = _sync(app, _period(app, books_user))
    with app.app_context():
        item = _item(db.session.get(CloseRequest, request_id), 'missing_amount')
        for bad in ({}, {'amount': 'abc'}, {'amount': '-5'}, {'amount': 'NaN'},
                    {'amount': '42.50', 'date': '2999-01-01'},
                    {'amount': '42.50', 'vendor': 'Renamed', 'date': 'soon'}):
            with pytest.raises(CloseError):
                answer_item(item, {'action': 'fields', 'values': bad}, books_user)
            receipt = db.session.get(Receipt, rid)
            # Nothing half-applied survives a refusal.
            assert receipt.amount is None and receipt.vendor_name == 'Corner Shop'

        answer_item(item, {'action': 'fields', 'values': {'amount': '1,042.50'}}, books_user)
        receipt = db.session.get(Receipt, rid)
        assert receipt.amount == Decimal('1042.50')
        assert receipt.is_verified is True
        assert item.status == CloseRequestItem.STATUS_SETTLED


def test_confirming_a_doubtful_reading_settles_it(app, books_user):
    rid = _receipt(app, books_user, processing_status=Receipt.STATUS_COMPLETE,
                   extraction_confidence=0.5, is_verified=False)
    request_id = _sync(app, _period(app, books_user))
    with app.app_context():
        item = _item(db.session.get(CloseRequest, request_id), 'low_confidence')
        answer_item(item, {'action': 'confirm'}, books_user)
        assert db.session.get(Receipt, rid).is_verified is True
        assert item.status == CloseRequestItem.STATUS_SETTLED


def test_a_receipt_sent_for_a_charge_is_stored_linked_and_read(app, books_user, extractor):
    conn = _connection(app, books_user)
    tid = _txn(app, books_user, conn, 186.40, name='AMAZON WEB SERVICES')
    request_id = _sync(app, _period(app, books_user))
    with app.app_context():
        item = _item(db.session.get(CloseRequest, request_id), 'missing_receipt')
        attach_evidence(item, _jpeg('aws.jpg'), books_user)

        txn = db.session.get(BankTransaction, tid)
        assert txn.match_status == 'matched' and txn.match_confidence is None
        receipt = db.session.get(Receipt, txn.matched_receipt_id)
        assert receipt.transaction_date == date(2026, 3, 12)     # the charge's month, not the photo's guess
        assert receipt.processing_status == Receipt.STATUS_COMPLETE
        assert receipt.amount == Decimal('186.40')
        assert item.status == CloseRequestItem.STATUS_SETTLED
        assert 'receipt_id' in item.response


def test_the_wrong_receipt_for_a_charge_becomes_a_new_question(app, books_user, extractor):
    extractor['amount'] = 40.00
    conn = _connection(app, books_user)
    _txn(app, books_user, conn, 186.40, name='AMAZON WEB SERVICES')
    period_id = _period(app, books_user)
    request_id = _sync(app, period_id)
    with app.app_context():
        request = db.session.get(CloseRequest, request_id)
        attach_evidence(_item(request, 'missing_receipt'), _jpeg(), books_user)
        mismatch = _item(request, 'evidence_mismatch')
        assert mismatch.status == CloseRequestItem.STATUS_OPEN
        assert mismatch.exception.severity == BLOCKING


def test_only_receipt_files_are_accepted(app, books_user):
    conn = _connection(app, books_user)
    _txn(app, books_user, conn, 186.40)
    request_id = _sync(app, _period(app, books_user))
    from utils.storage import StorageError
    with app.app_context():
        item = _item(db.session.get(CloseRequest, request_id), 'missing_receipt')
        with pytest.raises(StorageError):
            attach_evidence(item, FileStorage(stream=io.BytesIO(b'x'), filename='notes.txt',
                                              content_type='text/plain'), books_user)
        assert item.status == CloseRequestItem.STATUS_OPEN


# --- suggestions -----------------------------------------------------------------

def test_suggestions_come_from_what_the_customer_decided_not_a_model(app, books_user):
    _receipt(app, books_user, vendor_name='STAPLES #1142', category='Office Supplies',
             transaction_date=date(2026, 1, 5))
    _receipt(app, books_user, vendor_name='Staples', category='Office Supplies',
             transaction_date=date(2026, 2, 5))
    # Read by a model and never checked by anyone: not history.
    _receipt(app, books_user, vendor_name='Staples', category='Marketing',
             processing_status=Receipt.STATUS_COMPLETE, is_verified=False,
             extraction_confidence=0.9, transaction_date=date(2026, 2, 9))
    _receipt(app, books_user, vendor_name='Staples 0043', category=None)

    request_id = _sync(app, _period(app, books_user))
    with app.app_context():
        request = db.session.get(CloseRequest, request_id)
        assert questions.propose_for_request(request) == 1
        proposal = _item(request, 'uncategorized').proposal
        assert proposal['value'] == 'Office Supplies'
        assert proposal['source'] == 'history'
        assert proposal['confidence'] == 1.0
        assert proposal['reason'] == 'You filed Staples as Office Supplies the last 2 times.'
        assert questions.display_vendor('STAPLES #1142') == 'STAPLES'
        assert questions.display_vendor('Uber *Trip 0043-22') == 'Uber *Trip'
        assert questions.display_vendor('7-Eleven') == '7-Eleven'


def test_model_suggestions_are_checked_before_anyone_sees_them(app, books_user, monkeypatch):
    for vendor in ('Figma', 'Delta', "Joe's Diner"):
        _receipt(app, books_user, vendor_name=vendor, category=None)

    def fake_model(payload, **kwargs):
        ids = {p['vendor_or_description']: p['id'] for p in payload}
        assert all('Other' in p['choices'] for p in payload)
        return [
            {'id': ids['Figma'], 'value': 'Software & Subscriptions', 'confidence': 0.92,
             'reason': 'Figma is design software. card 4111 1111 1111 1111 ' + 'x' * 300},
            {'id': ids['Delta'], 'value': 'Crypto', 'confidence': 0.99, 'reason': 'Not a choice.'},
            {'id': ids["Joe's Diner"], 'value': 'Travel', 'confidence': 0.2, 'reason': 'Unsure.'},
            {'id': '99', 'value': 'Travel', 'confidence': 0.9, 'reason': 'No such item.'},
            'garbage',
        ]

    monkeypatch.setattr(questions, 'call_model', fake_model)
    request_id = _sync(app, _period(app, books_user))
    with app.app_context():
        request = db.session.get(CloseRequest, request_id)
        assert questions.propose_for_request(request) == 1
        by_vendor = {i.exception.detail['vendor']: i.proposal for i in request.items.all()}
        figma = by_vendor['Figma']
        assert (figma['value'], figma['source']) == ('Software & Subscriptions', 'model')
        assert len(figma['reason']) <= questions.MAX_REASON
        assert '4111 1111 1111 1111' not in figma['reason']
        assert by_vendor['Delta'] is None
        assert by_vendor["Joe's Diner"] is None


def test_a_model_outage_costs_suggestions_not_the_close(app, books_user, monkeypatch):
    _receipt(app, books_user, vendor_name='Figma', category=None)

    def outage(payload, **kwargs):
        raise RuntimeError('overloaded')

    monkeypatch.setattr(questions, 'call_model', outage)
    request_id = _sync(app, _period(app, books_user))
    with app.app_context():
        request = db.session.get(CloseRequest, request_id)
        assert questions.propose_for_request(request) == 0
        assert request.items.one().status == CloseRequestItem.STATUS_OPEN


def test_without_a_model_key_the_model_is_not_called(app, monkeypatch):
    with app.app_context():
        monkeypatch.setitem(app.config, 'CLAUDE_API_KEY', None)
        assert ORIGINAL_CALL_MODEL([{'id': '1'}]) == []


# --- the chase -----------------------------------------------------------------------

def test_the_chase_asks_at_most_three_times_on_schedule(app, books_user, channel):
    _, request_id = _open_request(app, books_user)
    with app.app_context():
        request = db.session.get(CloseRequest, request_id)
        token = request_token(request)

        first = send_request(request, NOW)
        assert first == {'sent': True, 'attempt': 1, 'channels': ['email'], 'errors': []}
        message = channel.sent[0]['message']
        assert message.subject == '2 things before March 2026 can close'
        assert '1 receipt and 1 quick question' in message.text
        assert '&lt;b&gt;Staples' in message.html and '<b>Staples' not in message.html
        assert f'/request#{token}' in message.html
        assert message.template_params == ['Maya', '2', 'March 2026']
        assert message.link_suffix == token

        assert send_request(request, NOW + timedelta(hours=2))['sent'] is False
        assert send_request(request, NOW + timedelta(days=2, hours=23))['sent'] is False
        assert send_request(request, NOW + timedelta(days=3))['attempt'] == 2
        assert channel.sent[1]['message'].subject.startswith('Still needed for March 2026')
        assert send_request(request, NOW + timedelta(days=6))['sent'] is False
        assert send_request(request, NOW + timedelta(days=7))['attempt'] == 3
        assert channel.sent[2]['message'].subject.startswith('Last reminder')
        assert send_request(request, NOW + timedelta(days=30))['sent'] is False

        assert len(channel.sent) == MAX_SENDS
        assert SentReminder.query.filter_by(kind='close_request').count() == MAX_SENDS


def test_a_retried_send_never_sends_the_same_reminder_twice(app, books_user, channel):
    _, request_id = _open_request(app, books_user)
    with app.app_context():
        request = db.session.get(CloseRequest, request_id)
        db.session.add(SentReminder(user_id=books_user, kind='close_request',
                                    reminder_key=f'close-request:{request.id}:1'))
        db.session.commit()
        assert send_request(request, NOW) == {'sent': False, 'reason': 'already sent'}
        assert channel.sent == []


def test_stopping_reminders_stops_messages_not_answers(app, books_user, channel):
    _, request_id = _open_request(app, books_user)
    with app.app_context():
        request = db.session.get(CloseRequest, request_id)
        stop_reminders(request)
        assert send_request(request, NOW)['reason'] == 'the customer asked for no more reminders'
        answer_item(_item(request, 'uncategorized'),
                    {'action': 'category', 'value': 'Office Supplies'}, books_user)
        assert channel.sent == []


def test_a_customer_nobody_can_reach_is_visible_not_silent(app, books_user):
    app._zeno_channels = [MemoryChannel(name='email', reachable=False)]
    try:
        _, request_id = _open_request(app, books_user)
        with app.app_context():
            request = db.session.get(CloseRequest, request_id)
            assert send_request(request, NOW)['reason'] == 'unreachable'
            assert request.sends == 0
            assert 'could not reach' in request.last_send_error
    finally:
        del app._zeno_channels


def test_a_failed_delivery_is_recorded_for_the_reviewer(app, books_user):
    app._zeno_channels = [MemoryChannel(name='whatsapp', fail=True)]
    try:
        _, request_id = _open_request(app, books_user)
        with app.app_context():
            request = db.session.get(CloseRequest, request_id)
            result = send_request(request, NOW)
            assert result['sent'] is False and result['attempt'] == 1
            assert request.sends == 1                     # the attempt is spent, not retried into spam
            assert request.last_send_error.startswith('whatsapp:')
    finally:
        del app._zeno_channels


def test_nothing_is_sent_when_nothing_is_waiting(app, books_user, channel):
    rid = _receipt(app, books_user, vendor_name='Staples', category=None)
    period_id = _period(app, books_user)
    request_id = _sync(app, period_id)
    with app.app_context():
        request = db.session.get(CloseRequest, request_id)
        answer_item(_item(request, 'uncategorized'),
                    {'action': 'category', 'value': 'Office Supplies'}, books_user)
        assert send_request(request, NOW)['sent'] is False
        assert channel.sent == []


# --- the closer --------------------------------------------------------------------------

def test_the_closer_waits_for_late_transactions_before_starting(app, books_user, channel):
    _receipt(app, books_user, category=None)
    with app.app_context():
        assert run_close_agent(books_user, today=date(2026, 4, 2)) == []
        assert ClosePeriod.query.filter_by(user_id=books_user).count() == 0

        runs = run_close_agent(books_user, today=date(2026, 4, 3))
        assert len(runs) == 1 and runs[0]['status'] == 'ok'
        assert ClosePeriod.query.filter_by(user_id=books_user).one().period_start == date(2026, 3, 1)


def test_the_closer_files_only_what_the_customers_history_makes_certain(app, books_user, channel):
    for day in (5, 6, 7):
        _receipt(app, books_user, vendor_name='Adobe', category='Software & Subscriptions',
                 transaction_date=date(2026, 2, day))
    for day, category in ((5, 'Travel'), (6, 'Travel'), (7, 'Meals & Entertainment')):
        _receipt(app, books_user, vendor_name='Uber', category=category,
                 transaction_date=date(2026, 2, day))
    for day in (5, 6, 7):   # a model's guesses, three times over, are still not a decision
        _receipt(app, books_user, vendor_name='Notion', category='Software & Subscriptions',
                 processing_status=Receipt.STATUS_COMPLETE, is_verified=False,
                 extraction_confidence=0.95, transaction_date=date(2026, 2, day))

    adobe = _receipt(app, books_user, vendor_name='ADOBE #88', category=None)
    uber = _receipt(app, books_user, vendor_name='Uber', category=None)
    notion = _receipt(app, books_user, vendor_name='Notion', category=None)

    with app.app_context():
        run_close_agent(books_user, today=date(2026, 4, 5))
        assert db.session.get(Receipt, adobe).category == 'Software & Subscriptions'
        assert db.session.get(Receipt, uber).category is None
        assert db.session.get(Receipt, notion).category is None

        event = LedgerEvent.query.filter_by(subject_id=adobe, field='category').one()
        assert (event.actor_kind, event.actor_id) == ('agent', 'close-agent')
        assert event.reason == 'Filed like the previous 3 receipts from ADOBE'


def test_the_closer_hands_over_a_clean_month_and_never_signs_it(app, books_user, channel):
    _receipt(app, books_user)
    with app.app_context():
        runs = run_close_agent(books_user, today=date(2026, 4, 5))
        period = ClosePeriod.query.filter_by(user_id=books_user).one()
        assert period.status == ClosePeriod.STATUS_IN_REVIEW
        assert period.closed_at is None and period.snapshot is None
        assert runs[0]['summary']['handover_reason'] == 'Nothing is waiting on the customer.'
        event = LedgerEvent.query.filter_by(subject_id=period.id, field='status').one()
        assert (event.actor_kind, event.actor_id) == ('agent', 'close-agent')
        # The agent's work is not reviewer time.
        assert reviewer_seconds(period) == 0


def test_the_closer_does_not_hand_over_while_a_receipt_is_being_read(app, books_user, channel):
    _receipt(app, books_user, processing_status=Receipt.STATUS_PENDING, amount=None, category=None)
    with app.app_context():
        run_close_agent(books_user, today=date(2026, 4, 5))
        assert ClosePeriod.query.filter_by(user_id=books_user).one().status == ClosePeriod.STATUS_OPEN


def test_the_closer_hands_over_after_the_last_reminder_goes_unanswered(app, books_user, channel):
    period_id, request_id = _open_request(app, books_user)
    with app.app_context():
        request = db.session.get(CloseRequest, request_id)
        request.sends = MAX_SENDS
        request.last_sent_at = datetime.utcnow() - timedelta(days=2)
        db.session.commit()

        run_close_agent(books_user, today=TODAY, trigger='reviewer', period_id=period_id)
        assert db.session.get(ClosePeriod, period_id).status == ClosePeriod.STATUS_OPEN

        request = db.session.get(CloseRequest, request_id)
        request.last_sent_at = datetime.utcnow() - timedelta(days=4)
        db.session.commit()
        runs = run_close_agent(books_user, today=TODAY, trigger='reviewer', period_id=period_id)
        assert db.session.get(ClosePeriod, period_id).status == ClosePeriod.STATUS_IN_REVIEW
        assert runs[0]['summary']['handover_reason'] == 'Asked 3 times; 2 still unanswered.'
        assert channel.sent == []


def test_the_close_agent_works_only_for_books_customers(app, test_user):
    _receipt(app, test_user)
    with app.app_context():
        assert run_close_agent(test_user, today=date(2026, 4, 5)) == []
        assert AgentRun.query.count() == 0


def test_the_sweep_queues_only_paying_books_customers(app, books_user, collecting):
    with app.app_context():
        db.session.add_all([
            User(email='tax@zeno.test', plan_tier='tax', subscription_status='active'),
            User(email='lapsed@zeno.test', plan_tier='books', subscription_status='canceled'),
        ])
        db.session.commit()
        assert sweep_close_agents({'today': '2026-04-05'}) == 1
        assert collecting.queued == [{'task': 'close_agent_run',
                                      'payload': {'user_id': str(books_user), 'today': '2026-04-05'}}]


# --- what people see ------------------------------------------------------------------------

def test_the_reviewer_gets_the_customers_words_as_a_suggested_reason(
        app, client, books_user, auth_headers, reviewer):
    conn = _connection(app, books_user)
    _txn(app, books_user, conn, 23.10, name='UBER TRIP')
    period_id = _period(app, books_user)
    request_id = _sync(app, period_id)
    with app.app_context():
        item = _item(db.session.get(CloseRequest, request_id), 'missing_receipt_small')
        answer_item(item, {'action': 'explain', 'note': 'Taxi to the client office'}, books_user)
        exception_id = str(item.close_exception_id)

    detail = client.get(f'/api/close/periods/{period_id}', headers=reviewer['headers']).json
    entry = detail['agent']['by_exception'][exception_id]
    assert entry['response']['note'] == 'Taxi to the client office'
    suggested = entry['suggested_note']
    assert suggested == ('Customer explained: "Taxi to the client office". '
                         'Bank record shows 23.10 to UBER TRIP on 2026-03-12.')

    waived = client.post(f'/api/close/exceptions/{exception_id}/waive',
                         json={'note': suggested}, headers=reviewer['headers'])
    assert waived.status_code == 200

    # The customer learns whether Zeno is asking them for anything -- not the brief.
    mine = client.get(f'/api/close/periods/{period_id}', headers=auth_headers).json
    assert 'by_exception' not in (mine['agent'] or {})


def test_the_link_opens_one_month_and_nothing_else(app, client, books_user):
    rid = _receipt(app, books_user, vendor_name='Staples', category=None,
                   image_url=f'{books_user}/secret-object-key.jpg')
    request_id = _sync(app, _period(app, books_user))
    token = _token(app, request_id)

    response = client.get('/api/requests/view', headers=_h(token))
    assert response.status_code == 200
    assert response.headers['Cache-Control'] == 'no-store'
    assert response.headers['Referrer-Policy'] == 'no-referrer'
    body = response.get_data(as_text=True)
    assert 'secret-object-key' not in body
    assert str(rid) not in body and str(books_user) not in body and token not in body
    assert response.json['month'] == 'March 2026'
    assert response.json['counts']['open'] == 1

    assert client.get('/api/requests/view').status_code == 404
    assert client.get('/api/requests/view', headers=_h('not-a-real-token')).status_code == 404
    assert client.get('/api/requests/view', headers=_h('x' * 500)).status_code == 404
    # Mail scanners follow links. Turning reminders off must take a deliberate POST.
    assert client.get('/api/requests/stop', headers=_h(token)).status_code == 405


def test_the_browser_is_allowed_to_send_the_request_token(client):
    # Server-side tests send any header they like. A browser asks first, and
    # this is the answer it gets.
    response = client.options('/api/requests/view', headers={
        'Origin': 'http://localhost:5173',
        'Access-Control-Request-Method': 'GET',
        'Access-Control-Request-Headers': 'x-request-token',
    })
    assert 'x-request-token' in response.headers.get('Access-Control-Allow-Headers', '').lower()


def test_a_link_cannot_answer_another_customers_question(app, client, books_user):
    _receipt(app, books_user, vendor_name='Staples', category=None)
    mine = _token(app, _sync(app, _period(app, books_user)))

    with app.app_context():
        other = User(email='other@zeno.test', plan_tier='books', subscription_status='active')
        db.session.add(other)
        db.session.commit()
        other_id = other.id
    theirs_receipt = _receipt(app, other_id, vendor_name='Secret Vendor', category=None)
    theirs = _sync(app, _period(app, other_id))
    with app.app_context():
        their_item = str(db.session.get(CloseRequest, theirs).items.one().id)

    response = client.post(f'/api/requests/items/{their_item}/answer', headers=_h(mine),
                           json={'action': 'category', 'value': 'Travel'})
    assert response.status_code == 404
    with app.app_context():
        assert db.session.get(Receipt, theirs_receipt).category is None


def test_answering_from_the_link(app, client, books_user, extractor):
    period_id, request_id = _open_request(app, books_user)
    token = _token(app, request_id)
    items = {i['kind']: i['id'] for i in client.get('/api/requests/view', headers=_h(token)).json['items']}

    answered = client.post(f'/api/requests/items/{items["uncategorized"]}/answer', headers=_h(token),
                           json={'action': 'category', 'value': 'Office Supplies'})
    assert answered.status_code == 200
    assert answered.json['counts']['settled'] == 1

    refused = client.post(f'/api/requests/items/{items["missing_receipt"]}/evidence', headers=_h(token),
                          data={'file': (io.BytesIO(b'hi'), 'notes.txt', 'text/plain')},
                          content_type='multipart/form-data')
    assert refused.status_code == 400
    assert refused.json['code'] == 'UNSUPPORTED_FILE_TYPE'

    added = client.post(f'/api/requests/items/{items["missing_receipt"]}/evidence', headers=_h(token),
                        data={'file': (io.BytesIO(b'jpeg-bytes'), 'aws.jpg', 'image/jpeg')},
                        content_type='multipart/form-data')
    assert added.status_code == 201
    assert added.json['status'] == 'satisfied'
    assert 'receipt_id' not in added.get_data(as_text=True)

    stopped = client.post('/api/requests/stop', headers=_h(token))
    assert stopped.status_code == 200 and stopped.json['reminders_stopped'] is True

    with app.app_context():
        db.session.get(ClosePeriod, period_id).status = ClosePeriod.STATUS_CLOSED
        db.session.commit()
    assert client.get('/api/requests/view', headers=_h(token)).json['status'] == 'closed'
    gone = client.post(f'/api/requests/items/{items["uncategorized"]}/answer', headers=_h(token),
                       json={'action': 'category', 'value': 'Travel'})
    assert gone.status_code == 410
    assert gone.json['code'] == 'REQUEST_GONE'


def test_an_expired_link_says_so(app, client, books_user):
    _, request_id = _open_request(app, books_user)
    token = _token(app, request_id)
    with app.app_context():
        db.session.get(CloseRequest, request_id).expires_at = datetime.utcnow() - timedelta(days=1)
        db.session.commit()
    response = client.get('/api/requests/view', headers=_h(token))
    assert response.status_code == 410
    assert response.json['code'] == 'REQUEST_GONE'


def test_signed_in_answers_are_the_customers_own(app, client, books_user, auth_headers, reviewer, channel):
    period_id, _ = _open_request(app, books_user)

    request = client.get(f'/api/close/periods/{period_id}/request', headers=auth_headers).json['request']
    item_id = next(i['id'] for i in request['items'] if i['kind'] == 'uncategorized')

    # A reviewer acting "on the customer's word" would erase the difference.
    assert client.post(f'/api/close/request-items/{item_id}/answer', headers=reviewer['headers'],
                       json={'action': 'category', 'value': 'Travel'}).status_code == 404
    answered = client.post(f'/api/close/request-items/{item_id}/answer', headers=auth_headers,
                           json={'action': 'category', 'value': 'Office Supplies'})
    assert answered.status_code == 200

    assert client.post(f'/api/close/periods/{period_id}/run-agent',
                       headers=auth_headers).status_code == 403
    ran = client.post(f'/api/close/periods/{period_id}/run-agent', headers=reviewer['headers'])
    assert ran.status_code == 200
    assert ran.json['runs'][0]['trigger'] == 'reviewer'
    assert ran.json['agent']['request']['sends'] == 1


# --- WhatsApp -----------------------------------------------------------------------------

def test_phone_numbers_need_a_country_code(app):
    assert normalize_phone('+91 98123-45678') == '+919812345678'
    assert normalize_phone('0091 (98123) 45678') == '+919812345678'
    assert normalize_phone('98123 45678') is None
    assert normalize_phone('+0 12345678') is None


def test_whatsapp_opt_in_needs_consent_and_a_real_number(client, auth_headers):
    no_consent = client.put('/api/account/whatsapp', headers=auth_headers,
                            json={'number': '+91 98123 45678'})
    assert no_consent.status_code == 400 and no_consent.json['code'] == 'CONSENT_REQUIRED'

    no_country = client.put('/api/account/whatsapp', headers=auth_headers,
                            json={'number': '98123 45678', 'consent': True})
    assert no_country.status_code == 400 and no_country.json['code'] == 'INVALID_PHONE'

    ok = client.put('/api/account/whatsapp', headers=auth_headers,
                    json={'number': '+91 98123-45678', 'consent': True})
    assert ok.status_code == 200
    assert ok.json['number'] == '+919812345678' and ok.json['opted_in_at']

    removed = client.delete('/api/account/whatsapp', headers=auth_headers)
    assert removed.json['number'] is None and removed.json['opted_in_at'] is None


def test_whatsapp_sends_an_approved_template_only_to_people_who_opted_in(app, books_user, monkeypatch):
    import requests

    monkeypatch.setenv('WHATSAPP_ACCESS_TOKEN', 'test-token')
    monkeypatch.setenv('WHATSAPP_PHONE_NUMBER_ID', '123456')
    monkeypatch.setenv('WHATSAPP_CLOSE_TEMPLATE', 'zeno_close_request')

    class Response:
        status_code = 200

    calls, response = [], Response()
    monkeypatch.setattr(requests, 'post',
                        lambda url, json, headers, timeout: calls.append((url, json)) or response)

    message = Message(subject='s', html='h', text='t',
                      template_params=['Maya', '2', 'March 2026'], link_suffix='tok123')
    with app.app_context():
        user = db.session.get(User, books_user)
        channel = WhatsAppChannel()
        assert channel.configured() and not channel.available(user)

        user.whatsapp_number = '+919812345678'
        assert not channel.available(user)          # a number is not permission
        with pytest.raises(ChannelError):
            channel.send(user, message)

        user.whatsapp_opt_in_at = datetime.utcnow()
        assert channel.available(user)
        channel.send(user, message)

        url, body = calls[0]
        assert url.endswith('/123456/messages')
        assert body['to'] == '919812345678'
        assert body['template']['name'] == 'zeno_close_request'
        assert [p['text'] for p in body['template']['components'][0]['parameters']] == \
            ['Maya', '2', 'March 2026']
        assert body['template']['components'][1]['parameters'][0]['text'] == 'tok123'

        response.status_code = 400
        with pytest.raises(ChannelError) as refused:
            channel.send(user, message)
        assert '9812345678' not in str(refused.value)
