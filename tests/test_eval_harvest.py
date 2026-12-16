"""The eval corpus from customers' corrections, and choosing the routing threshold.

A labelled example that is not really a label -- a model's unchecked guess,
a hand-typed receipt, a deleted document -- makes every number built on the
corpus wrong in a way no one can see. So most of these tests are about what
is *not* allowed in.
"""

import uuid

import pytest

from models import db, EvalCase, Receipt, User
from utils.evaluation import (
    evaluate, format_routing_table, harvest_eval_cases, load_db_corpus, make_extractor,
    routing_table,
)
from utils.evaluation.corpus import CorpusError
from utils.ledger import ACTOR_CUSTOMER, actor

READING = {'vendor': 'Blue Bottle Coffee', 'amount': 10.62, 'currency': 'EUR',
           'date': '2026-03-04', 'category': 'Meals & Entertainment', 'confidence': 0.91,
           '_meta': {'model': 'claude-haiku-4-5-20251001', 'route': 'fast', 'calls': []}}


def _customer(app, email='maya@studio.dev'):
    with app.app_context():
        user = User(email=email, full_name='Maya')
        db.session.add(user)
        db.session.commit()
        return user.id


def _read_receipt(app, user_id, monkeypatch, reading=READING):
    """A receipt uploaded and read by the model, exactly as production does it."""
    import utils.ai_extractor
    from utils.receipt_tasks import extract_receipt

    monkeypatch.setattr(utils.ai_extractor, 'extract_receipt_data', lambda url: dict(reading))
    with app.app_context():
        receipt = Receipt(user_id=user_id, image_url=f'{user_id}/{uuid.uuid4()}.jpg',
                          processing_status=Receipt.STATUS_PENDING, currency='USD')
        db.session.add(receipt)
        db.session.commit()
        extract_receipt({'receipt_id': str(receipt.id)})
        return receipt.id


def _as_customer(app, user_id, receipt_id, **changes):
    with app.app_context(), actor(ACTOR_CUSTOMER, actor_id=user_id):
        receipt = db.session.get(Receipt, receipt_id)
        for field, value in changes.items():
            setattr(receipt, field, value)
        db.session.commit()


def test_a_correction_becomes_a_labelled_miss(app, monkeypatch):
    user = _customer(app)
    receipt_id = _read_receipt(app, user, monkeypatch)
    _as_customer(app, user, receipt_id, amount=12.62)

    with app.app_context():
        assert harvest_eval_cases() == {'cases': 1, 'corrected': 1, 'confirmed': 0, 'removed': 0}
        case = EvalCase.query.one()
        assert case.expected == {'amount': 12.62}           # only what a person set
        assert case.recorded_prediction['amount'] == '10.62'
        assert case.recorded_prediction['confidence'] == 0.91
        assert case.corrected_fields == ['amount']
        assert case.model == 'claude-haiku-4-5-20251001'


def test_a_verified_receipt_labels_everything_the_model_read(app, monkeypatch):
    user = _customer(app)
    receipt_id = _read_receipt(app, user, monkeypatch)
    _as_customer(app, user, receipt_id, is_verified=True)

    with app.app_context():
        harvest_eval_cases()
        case = EvalCase.query.one()
        assert case.source == 'confirmed' and case.corrected_fields == []
        assert set(case.expected) == {'vendor', 'amount', 'date', 'category', 'currency'}


def test_a_reading_nobody_checked_is_not_truth(app, monkeypatch):
    _read_receipt(app, _customer(app), monkeypatch)
    with app.app_context():
        assert harvest_eval_cases()['cases'] == 0


def test_a_hand_typed_receipt_is_not_an_extraction_example(app):
    user = _customer(app)
    with app.app_context(), actor(ACTOR_CUSTOMER, actor_id=user):
        db.session.add(Receipt(user_id=user, vendor_name='Corner Shop', amount=5, currency='USD',
                               processing_status=Receipt.STATUS_MANUAL, is_verified=True,
                               image_url=f'{user}/typed.jpg'))
        db.session.commit()
    with app.app_context():
        assert harvest_eval_cases()['cases'] == 0


def test_deleted_receipts_and_test_accounts_leave_the_corpus(app, monkeypatch):
    user = _customer(app)
    receipt_id = _read_receipt(app, user, monkeypatch)
    _as_customer(app, user, receipt_id, is_verified=True)

    tester = _customer(app, 'qa@example.com')
    test_receipt = _read_receipt(app, tester, monkeypatch)
    _as_customer(app, tester, test_receipt, is_verified=True)

    with app.app_context():
        assert harvest_eval_cases()['cases'] == 1
        assert harvest_eval_cases(include_test=True)['cases'] == 2

    _as_customer(app, user, receipt_id, is_deleted=True)
    with app.app_context():
        result = harvest_eval_cases()
        assert result['cases'] == 0 and result['removed'] == 2
        with pytest.raises(CorpusError):
            load_db_corpus()


def test_harvesting_twice_changes_nothing(app, monkeypatch):
    user = _customer(app)
    receipt_id = _read_receipt(app, user, monkeypatch)
    _as_customer(app, user, receipt_id, category='Travel')
    with app.app_context():
        first = harvest_eval_cases()
        second = harvest_eval_cases()
        assert first['cases'] == second['cases'] == 1 and second['removed'] == 0
        assert EvalCase.query.count() == 1


def test_production_can_be_scored_without_calling_a_model(app, monkeypatch):
    user = _customer(app)
    right = _read_receipt(app, user, monkeypatch)
    _as_customer(app, user, right, is_verified=True)
    wrong = _read_receipt(app, user, monkeypatch)
    _as_customer(app, user, wrong, category='Travel')

    with app.app_context():
        harvest_eval_cases()
        report = evaluate(make_extractor('recorded'), entries=load_db_corpus())
        assert report['documents_scored'] == 2
        assert report['document_accuracy'] == 0.5
        assert report['per_field']['category'] == {'scored': 2, 'correct': 1, 'accuracy': 0.5}


def _report_for(outcomes, model_cost):
    """A keep_results report from scripted per-document outcomes."""
    entries = [{'id': doc_id, 'expected': {'amount': 10.0}} for doc_id in outcomes]

    def extractor(entry):
        right, confidence, missing = outcomes[entry['id']]
        return {'amount': 10.0 if right else 99.0, 'confidence': confidence,
                '_meta': {'route': 'fast', 'checks': ['no date'] if missing else [],
                          'calls': [{'model': 'claude-haiku-4-5-20251001' if model_cost == 'fast'
                                     else 'claude-sonnet-5', 'input_tokens': 1000, 'output_tokens': 100}]}}

    return evaluate(extractor, entries=entries, keep_results=True)


def test_the_routing_table_recommends_the_cheapest_threshold_that_keeps_accuracy():
    # The fast model is right when it is sure, wrong when it is not.
    fast = _report_for({
        'a': (True, 0.97, False), 'b': (True, 0.93, False), 'c': (False, 0.72, False),
        'd': (False, 0.55, False), 'e': (True, 0.99, True),
    }, 'fast')
    strong = _report_for({doc: (True, 0.95, False) for doc in 'abcde'}, 'strong')

    table = routing_table(fast, strong, thresholds=(0.6, 0.8, 0.95))
    rows = {r['policy']: r for r in table['rows']}
    assert rows['fast only']['document_accuracy'] == 0.6
    assert rows['strong only']['document_accuracy'] == 1.0
    assert rows['escalate below 0.60']['document_accuracy'] == 0.8     # misses c
    assert rows['escalate below 0.80']['document_accuracy'] == 1.0
    assert rows['escalate below 0.80']['strong_share'] == 0.6          # c, d, and e (no date)
    assert table['recommended']['threshold'] == 0.8                   # 0.95 is as right but dearer
    assert rows['escalate below 0.80']['cost_per_document_usd'] < rows['strong only']['cost_per_document_usd'] + \
        rows['fast only']['cost_per_document_usd']

    text = format_routing_table(table)
    assert 'Recommended: escalate below 0.80' in text


def test_the_cli_harvests_and_scores_production(app, monkeypatch):
    user = _customer(app)
    receipt_id = _read_receipt(app, user, monkeypatch)
    _as_customer(app, user, receipt_id, is_verified=True)

    runner = app.test_cli_runner()
    harvested = runner.invoke(args=['harvest-eval-cases'])
    assert harvested.exit_code == 0 and '1 cases (0 corrected, 1 confirmed)' in harvested.output

    scored = runner.invoke(args=['eval-extraction', '--source', 'db', '--route', 'recorded'])
    assert scored.exit_code == 0, scored.output
    assert 'every field' in scored.output and '100.0%' in scored.output
