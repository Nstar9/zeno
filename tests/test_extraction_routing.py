"""Reading receipts: fast model first, strong model when it matters.

What these protect:

  * a clean receipt costs one fast call, and nothing more;
  * a doubtful or incomplete reading always gets a second, stronger look;
  * no value is ever invented -- not a date, not a category;
  * every call is recorded with its tokens, including the ones that failed,
    so cost per document is measured, not assumed.
"""

import uuid
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest

from models import db, LedgerEvent, ModelCall, Receipt
from utils import ai_extractor
from utils.ai_extractor import (
    FAST_MODEL, STRONG_MODEL, ExtractionError, extract_receipt_data, normalize,
)
from utils.model_costs import add_calls, cost_summary, cost_usd

CLEAN = {'vendor': 'Blue Bottle Coffee', 'amount': 10.62, 'currency': 'USD',
         'date': '2026-03-04', 'category': 'Meals & Entertainment', 'confidence': 0.97}


class FakeClient:
    """Stands in for the Anthropic client: one scripted reply per model."""

    def __init__(self, replies):
        self.replies = replies
        self.models = []

    @property
    def messages(self):
        return self

    def create(self, **kwargs):
        model = kwargs['model']
        self.models.append(model)
        assert kwargs['tool_choice'] == {'type': 'tool', 'name': 'record_receipt'}
        reply = self.replies[model]
        if isinstance(reply, Exception):
            raise reply
        content = [] if reply is None else [SimpleNamespace(type='tool_use', input=reply)]
        return SimpleNamespace(content=content, usage=SimpleNamespace(input_tokens=1500, output_tokens=90))


@pytest.fixture(autouse=True)
def no_download(monkeypatch):
    monkeypatch.setattr(ai_extractor, 'load_document', lambda url: {'type': 'image', 'source': {}})


def test_a_clean_receipt_is_read_once_by_the_fast_model(app):
    client = FakeClient({FAST_MODEL: CLEAN})
    with app.app_context():
        reading = extract_receipt_data('key.jpg', client=client)
    assert client.models == [FAST_MODEL]
    assert reading['amount'] == 10.62
    meta = reading['_meta']
    assert (meta['route'], meta['model'], meta['escalated_because']) == ('fast', FAST_MODEL, [])
    assert meta['calls'][0]['input_tokens'] == 1500


@pytest.mark.parametrize('fast_reply, reason', [
    ({**CLEAN, 'confidence': 0.62}, 'confidence 0.62 is below 0.85'),
    ({**CLEAN, 'amount': None}, 'no amount'),
    ({**CLEAN, 'date': None}, 'no date'),
    ({**CLEAN, 'vendor': ''}, 'no vendor'),
    (RuntimeError('overloaded'), 'fast model failed'),
    (None, 'fast model failed'),
])
def test_a_doubtful_reading_gets_a_stronger_look(app, fast_reply, reason):
    client = FakeClient({FAST_MODEL: fast_reply, STRONG_MODEL: CLEAN})
    with app.app_context():
        reading = extract_receipt_data('key.jpg', client=client)
    assert client.models == [FAST_MODEL, STRONG_MODEL]
    meta = reading['_meta']
    assert (meta['route'], meta['model']) == ('escalated', STRONG_MODEL)
    assert any(r.startswith(reason) for r in meta['escalated_because'])
    assert len(meta['calls']) == 2


def test_forcing_a_route_calls_exactly_one_model(app):
    with app.app_context():
        fast = FakeClient({FAST_MODEL: {**CLEAN, 'confidence': 0.1}})
        assert extract_receipt_data('k', route='fast', client=fast)['_meta']['model'] == FAST_MODEL
        assert fast.models == [FAST_MODEL]

        strong = FakeClient({STRONG_MODEL: CLEAN})
        assert extract_receipt_data('k', route='strong', client=strong)['_meta']['model'] == STRONG_MODEL
        assert strong.models == [STRONG_MODEL]


def test_nothing_is_invented(app):
    today = date(2026, 9, 13)
    with app.app_context():
        reading = normalize({
            'vendor': '  ', 'amount': '-5', 'currency': 'dollars',
            'date': '2031-01-01', 'category': 'Groceries', 'confidence': 'very',
        }, today=today)
        assert reading == {'vendor': None, 'amount': None, 'currency': None, 'date': None,
                           'category': None, 'tax_amount': None, 'tax_id': None,
                           'invoice_number': None, 'confidence': 0.0}
        assert reading['date'] is None           # not today
        assert reading['category'] is None       # not "Other"
        assert normalize({'amount': float('nan'), 'date': '1969-12-31'}, today=today)['amount'] is None
        assert normalize({'date': '1969-12-31'}, today=today)['date'] is None
        assert normalize({'date': (today + timedelta(days=1)).isoformat()}, today=today)['date'] is not None
        assert normalize({'currency': 'inr'}, today=today)['currency'] == 'INR'


def test_when_both_models_fail_the_error_carries_what_was_spent(app):
    client = FakeClient({FAST_MODEL: RuntimeError('down'), STRONG_MODEL: RuntimeError('down too')})
    with app.app_context(), pytest.raises(ExtractionError) as failed:
        extract_receipt_data('key.jpg', client=client)
    assert [c['model'] for c in failed.value.calls] == [FAST_MODEL, STRONG_MODEL]
    assert all(c['outcome'] == 'error' for c in failed.value.calls)


def test_a_strong_model_outage_keeps_the_fast_reading_and_says_why(app):
    client = FakeClient({FAST_MODEL: {**CLEAN, 'confidence': 0.5}, STRONG_MODEL: RuntimeError('down')})
    with app.app_context():
        reading = extract_receipt_data('key.jpg', client=client)
    assert reading['_meta']['route'] == 'escalation_failed'
    assert reading['confidence'] == 0.5          # its own doubt travels with it


def test_cost_comes_from_tokens_and_unknown_prices_are_not_free():
    assert cost_usd(FAST_MODEL, 1_000_000, 0) == 1.00
    assert cost_usd(FAST_MODEL, 1500, 90) == pytest.approx(0.00195)
    assert cost_usd('some-new-model', 1500, 90) is None


# --- recording -------------------------------------------------------------------

def _pending_receipt(app, user_id):
    with app.app_context():
        receipt = Receipt(user_id=user_id, image_url=f'{user_id}/{uuid.uuid4()}.jpg',
                          processing_status=Receipt.STATUS_PENDING, currency='USD')
        db.session.add(receipt)
        db.session.commit()
        return receipt.id


def test_extraction_records_every_call_and_which_model_said_what(app, test_user, monkeypatch):
    from utils.receipt_tasks import extract_receipt

    client = FakeClient({FAST_MODEL: {**CLEAN, 'confidence': 0.6}, STRONG_MODEL: CLEAN})
    monkeypatch.setattr(ai_extractor, '_client', lambda: client)
    receipt_id = _pending_receipt(app, test_user)

    with app.app_context():
        extract_receipt({'receipt_id': str(receipt_id)})
        calls = ModelCall.query.filter_by(subject_id=receipt_id).order_by(ModelCall.created_at).all()
        assert [c.model for c in calls] == [FAST_MODEL, STRONG_MODEL]
        assert all(c.purpose == 'receipt_extraction' and c.user_id == test_user for c in calls)

        event = LedgerEvent.query.filter_by(subject_id=receipt_id, field='vendor_name').one()
        assert event.actor_kind == 'model'
        assert (event.detail['model'], event.detail['route']) == (STRONG_MODEL, 'escalated')
        assert event.detail['escalated_because'] == ['confidence 0.60 is below 0.85']


def test_a_failed_extraction_still_records_what_it_cost(app, test_user, monkeypatch):
    from utils.receipt_tasks import extract_receipt

    client = FakeClient({FAST_MODEL: RuntimeError('down'), STRONG_MODEL: RuntimeError('down')})
    monkeypatch.setattr(ai_extractor, '_client', lambda: client)
    receipt_id = _pending_receipt(app, test_user)

    with app.app_context():
        with pytest.raises(ExtractionError):
            extract_receipt({'receipt_id': str(receipt_id)})
        assert db.session.get(Receipt, receipt_id).processing_status == Receipt.STATUS_FAILED
        assert ModelCall.query.filter_by(subject_id=receipt_id, outcome='error').count() == 2


def test_cost_per_receipt_and_escalation_are_reported(app, test_user):
    with app.app_context():
        one, two = uuid.uuid4(), uuid.uuid4()
        add_calls(db.session, [{'model': FAST_MODEL, 'input_tokens': 1000, 'output_tokens': 100}],
                  'receipt_extraction', user_id=test_user, subject_type='receipt', subject_id=one)
        add_calls(db.session, [{'model': FAST_MODEL, 'input_tokens': 1000, 'output_tokens': 100},
                               {'model': STRONG_MODEL, 'input_tokens': 1000, 'output_tokens': 100}],
                  'receipt_extraction', user_id=test_user, subject_type='receipt', subject_id=two)
        add_calls(db.session, [{'model': 'mystery-model', 'input_tokens': 5}], 'close_questions')
        db.session.commit()

        summary = cost_summary(since=datetime.utcnow() - timedelta(days=1))
        receipts = summary['purposes']['receipt_extraction']
        assert (receipts['calls'], receipts['subjects'], receipts['escalation_rate']) == (3, 2, 0.5)
        expected_total = 2 * cost_usd(FAST_MODEL, 1000, 100) + cost_usd(STRONG_MODEL, 1000, 100)
        assert receipts['cost_usd'] == pytest.approx(expected_total)
        assert receipts['cost_per_subject_usd'] == pytest.approx(expected_total / 2, abs=1e-6)
        assert summary['unpriced_calls'] == 1


def test_only_the_founder_sees_model_costs(client, auth_headers, app, monkeypatch):
    from flask_jwt_extended import create_access_token
    from models import User

    monkeypatch.setenv('ADMIN_EMAILS', 'founder@zeno.test')
    with app.app_context():
        founder = User(email='founder@zeno.test', full_name='Founder')
        db.session.add(founder)
        db.session.commit()
        headers = {'Authorization': f'Bearer {create_access_token(identity=str(founder.id))}'}

    assert client.get('/api/admin/model-costs', headers=auth_headers).status_code == 403
    response = client.get('/api/admin/model-costs', headers=headers)
    assert response.status_code == 200 and 'purposes' in response.json
