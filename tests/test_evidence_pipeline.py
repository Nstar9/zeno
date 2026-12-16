"""The async evidence pipeline.

Extraction runs in a Cloud Tasks worker rather than inside the HTTP request
(docs/ARCHITECTURE.md §2). Two properties are load-bearing and every test
here exists to protect one of them:

**Idempotent** -- the same task may arrive twice, and running it twice must
leave the same result as running it once.

**At-least-once** -- losing a customer's receipt is worse than processing it
twice, so transient failures raise and let the queue retry.
"""

import io
import uuid
from datetime import date

import pytest

from models import db, Receipt
from utils.tasks import (
    CollectingBackend,
    InlineBackend,
    TaskError,
    enqueue,
    get_handler,
    get_queue,
    registered_tasks,
    reset_queue,
    task,
)
from utils.receipt_tasks import EXTRACT_RECEIPT, extract_receipt, queue_extraction


@pytest.fixture
def queue(app):
    with app.app_context():
        reset_queue()
        yield get_queue()
        reset_queue()


@pytest.fixture
def collecting(app):
    """Records tasks without running them."""
    with app.app_context():
        reset_queue()
        app._zeno_queue = CollectingBackend()
        yield app._zeno_queue
        reset_queue()


def _pending_receipt(app, user_id, **kwargs):
    with app.app_context():
        receipt = Receipt(
            user_id=user_id,
            image_url=f'{user_id}/{uuid.uuid4()}.jpg',
            processing_status=Receipt.STATUS_PENDING,
            currency='USD',
            **kwargs,
        )
        db.session.add(receipt)
        db.session.commit()
        return receipt.id


EXTRACTED = {
    'vendor': 'Blue Bottle Coffee',
    'amount': 12.5,
    'currency': 'USD',
    'date': '2026-03-04',
    'category': 'Meals & Entertainment',
    'confidence': 0.93,
}


# --- the queue itself ------------------------------------------------------

def test_tests_run_tasks_inline(queue):
    assert isinstance(queue, InlineBackend)
    assert queue.name == 'inline'


def test_the_extraction_handler_is_registered():
    assert EXTRACT_RECEIPT in registered_tasks()
    assert get_handler(EXTRACT_RECEIPT) is extract_receipt


def test_queueing_an_unknown_task_fails_loudly(app, queue):
    with app.app_context():
        with pytest.raises(TaskError, match='unknown task'):
            enqueue('no_such_task', {})


def test_a_payload_that_is_not_json_is_refused(app, queue):
    with app.app_context():
        with pytest.raises(TaskError, match='not JSON'):
            enqueue(EXTRACT_RECEIPT, {'when': date(2026, 1, 1)})


def test_duplicate_handler_names_are_refused():
    with pytest.raises(TaskError, match='duplicate task handler'):
        @task(EXTRACT_RECEIPT)
        def another(payload):
            ...


# --- extraction ------------------------------------------------------------

def test_extraction_fills_an_empty_receipt(app, test_user, queue, monkeypatch):
    import utils.ai_extractor
    monkeypatch.setattr(utils.ai_extractor, 'extract_receipt_data', lambda url: EXTRACTED)

    receipt_id = _pending_receipt(app, test_user)

    with app.app_context():
        extract_receipt({'receipt_id': str(receipt_id)})
        receipt = db.session.get(Receipt, receipt_id)

        assert receipt.processing_status == Receipt.STATUS_COMPLETE
        assert receipt.vendor_name == 'Blue Bottle Coffee'
        assert float(receipt.amount) == 12.5
        assert receipt.transaction_date == date(2026, 3, 4)
        assert receipt.category == 'Meals & Entertainment'
        assert float(receipt.extraction_confidence) == 0.93
        assert receipt.processed_at is not None
        assert receipt.processing_error is None


def test_a_human_correction_is_never_overwritten(app, test_user, queue, monkeypatch):
    """The whole reason re-running a task is safe."""
    import utils.ai_extractor
    monkeypatch.setattr(utils.ai_extractor, 'extract_receipt_data', lambda url: EXTRACTED)

    receipt_id = _pending_receipt(app, test_user, vendor_name='Corrected By Hand')

    with app.app_context():
        extract_receipt({'receipt_id': str(receipt_id)})
        receipt = db.session.get(Receipt, receipt_id)

        assert receipt.vendor_name == 'Corrected By Hand'
        # Fields the customer left alone are still filled in.
        assert float(receipt.amount) == 12.5


def test_running_the_same_task_twice_changes_nothing(app, test_user, queue, monkeypatch):
    import utils.ai_extractor

    calls = []

    def counting_extractor(url):
        calls.append(url)
        return EXTRACTED

    monkeypatch.setattr(utils.ai_extractor, 'extract_receipt_data', counting_extractor)
    receipt_id = _pending_receipt(app, test_user)

    with app.app_context():
        extract_receipt({'receipt_id': str(receipt_id)})
        extract_receipt({'receipt_id': str(receipt_id)})   # duplicate delivery

        assert len(calls) == 1, 'a completed receipt must not be re-extracted'
        receipt = db.session.get(Receipt, receipt_id)
        assert receipt.processing_status == Receipt.STATUS_COMPLETE


def test_card_numbers_are_masked_out_of_the_vendor(app, test_user, queue, monkeypatch):
    import utils.ai_extractor
    monkeypatch.setattr(
        utils.ai_extractor, 'extract_receipt_data',
        lambda url: {**EXTRACTED, 'vendor': 'STORE 4111 1111 1111 1111'},
    )
    receipt_id = _pending_receipt(app, test_user)

    with app.app_context():
        extract_receipt({'receipt_id': str(receipt_id)})
        receipt = db.session.get(Receipt, receipt_id)
        assert '4111 1111 1111 1111' not in receipt.vendor_name


def test_an_unparseable_date_is_left_empty_not_invented(app, test_user, queue, monkeypatch):
    """An invented date lands a deduction in the wrong tax year."""
    import utils.ai_extractor
    monkeypatch.setattr(
        utils.ai_extractor, 'extract_receipt_data',
        lambda url: {**EXTRACTED, 'date': 'sometime last spring'},
    )
    receipt_id = _pending_receipt(app, test_user)

    with app.app_context():
        extract_receipt({'receipt_id': str(receipt_id)})
        receipt = db.session.get(Receipt, receipt_id)
        assert receipt.transaction_date is None
        assert receipt.processing_status == Receipt.STATUS_COMPLETE


# --- failure -------------------------------------------------------------

def test_a_transient_failure_is_recorded_and_re_raised(app, test_user, queue, monkeypatch):
    """Raising is what makes the queue retry. Swallowing it loses the receipt."""
    import utils.ai_extractor

    def failing(url):
        raise RuntimeError('model timeout')

    monkeypatch.setattr(utils.ai_extractor, 'extract_receipt_data', failing)
    receipt_id = _pending_receipt(app, test_user)

    with app.app_context():
        with pytest.raises(RuntimeError, match='model timeout'):
            extract_receipt({'receipt_id': str(receipt_id)})

        receipt = db.session.get(Receipt, receipt_id)
        assert receipt.processing_status == Receipt.STATUS_FAILED
        assert 'model timeout' in receipt.processing_error


def test_a_retry_after_failure_succeeds(app, test_user, queue, monkeypatch):
    import utils.ai_extractor

    attempts = {'n': 0}

    def flaky(url):
        attempts['n'] += 1
        if attempts['n'] == 1:
            raise RuntimeError('rate limited')
        return EXTRACTED

    monkeypatch.setattr(utils.ai_extractor, 'extract_receipt_data', flaky)
    receipt_id = _pending_receipt(app, test_user)

    with app.app_context():
        with pytest.raises(RuntimeError):
            extract_receipt({'receipt_id': str(receipt_id)})
        extract_receipt({'receipt_id': str(receipt_id)})   # the queue retries

        receipt = db.session.get(Receipt, receipt_id)
        assert receipt.processing_status == Receipt.STATUS_COMPLETE
        assert receipt.vendor_name == 'Blue Bottle Coffee'
        assert receipt.processing_error is None


def test_a_deleted_receipt_is_not_an_error(app, test_user, queue):
    """Deleted between upload and processing. Must not retry forever."""
    receipt_id = _pending_receipt(app, test_user)
    with app.app_context():
        receipt = db.session.get(Receipt, receipt_id)
        receipt.is_deleted = True
        db.session.commit()

        extract_receipt({'receipt_id': str(receipt_id)})  # no exception


@pytest.mark.parametrize('payload', [{}, {'receipt_id': None}, {'receipt_id': 'not-a-uuid'}])
def test_a_malformed_task_does_not_raise(app, queue, payload):
    """Raising would retry an unroutable task five times to no purpose."""
    with app.app_context():
        extract_receipt(payload)


# --- the upload path -------------------------------------------------------

def test_upload_creates_a_pending_row_and_queues_extraction(
    app, client, test_user, auth_headers, collecting
):
    resp = client.post(
        '/api/receipts/upload',
        data={'file': (io.BytesIO(b'jpeg-bytes'), 'receipt.jpg', 'image/jpeg')},
        content_type='multipart/form-data',
        headers=auth_headers,
    )
    assert resp.status_code in (200, 201), resp.get_json()

    with app.app_context():
        receipt = Receipt.query.filter_by(user_id=test_user).first()
        assert receipt.processing_status == Receipt.STATUS_PENDING

    assert len(collecting.queued) == 1
    queued = collecting.queued[0]
    assert queued['task'] == EXTRACT_RECEIPT
    assert queued['payload'] == {'receipt_id': str(receipt.id)}


def test_upload_no_longer_invents_a_vendor_and_a_zero_amount(
    app, client, test_user, auth_headers, collecting
):
    """It used to write "Receipt Upload" and $0.00 when extraction failed.

    An empty row that says "reading this" is honest. A row with invented
    numbers in a financial product is not.
    """
    client.post(
        '/api/receipts/upload',
        data={'file': (io.BytesIO(b'jpeg-bytes'), 'receipt.jpg', 'image/jpeg')},
        content_type='multipart/form-data',
        headers=auth_headers,
    )

    with app.app_context():
        receipt = Receipt.query.filter_by(user_id=test_user).first()
        assert receipt.vendor_name is None
        assert receipt.amount is None
        assert receipt.transaction_date is None


def test_a_queue_outage_does_not_fail_a_stored_upload(app, test_user, queue, monkeypatch):
    """The receipt is safely stored. Reporting failure would be a lie, and
    would push the customer to upload it again."""
    import utils.tasks

    def broken(task_name, payload):
        raise RuntimeError('queue unreachable')

    with app.app_context():
        monkeypatch.setattr(utils.tasks, 'enqueue', broken)
        assert queue_extraction(uuid.uuid4()) is False


# --- the worker endpoint ---------------------------------------------------

def test_worker_runs_a_known_task(app, client, test_user, queue, monkeypatch):
    import utils.ai_extractor
    monkeypatch.setattr(utils.ai_extractor, 'extract_receipt_data', lambda url: EXTRACTED)

    receipt_id = _pending_receipt(app, test_user)

    resp = client.post(
        f'/internal/tasks/{EXTRACT_RECEIPT}', json={'receipt_id': str(receipt_id)}
    )
    assert resp.status_code == 200
    assert resp.get_json()['ok'] is True


def test_worker_rejects_an_unknown_task_without_retrying(app, client):
    """400, not 500: an unknown name will never become known by retrying."""
    resp = client.post('/internal/tasks/nonexistent', json={})
    assert resp.status_code == 400


def test_worker_returns_500_so_the_queue_retries(app, client, test_user, queue, monkeypatch):
    import utils.ai_extractor

    def failing(url):
        raise RuntimeError('model timeout')

    monkeypatch.setattr(utils.ai_extractor, 'extract_receipt_data', failing)
    receipt_id = _pending_receipt(app, test_user)

    resp = client.post(
        f'/internal/tasks/{EXTRACT_RECEIPT}', json={'receipt_id': str(receipt_id)}
    )
    assert resp.status_code == 500


def test_worker_requires_auth_when_configured(app, client):
    """The URL being reachable is not authorisation."""
    app.config['TASKS_REQUIRE_AUTH'] = True
    try:
        resp = client.post(f'/internal/tasks/{EXTRACT_RECEIPT}', json={})
        assert resp.status_code == 401
    finally:
        app.config['TASKS_REQUIRE_AUTH'] = False


def test_production_config_requires_worker_auth():
    """A regression guard on the setting that keeps the pipeline private."""
    from config import ProductionConfig

    assert getattr(ProductionConfig, 'TASKS_REQUIRE_AUTH', True) is not False


def test_the_task_list_is_not_public(app, client, monkeypatch):
    """Which tasks the worker runs is a map of the system. Only the queue's
    own identity may read it, the same as running one."""
    monkeypatch.setitem(app.config, 'TASKS_REQUIRE_AUTH', True)
    assert client.get('/internal/tasks/_registered').status_code == 401
    assert client.get('/internal/tasks/_registered',
                      headers={'Authorization': 'Bearer not-a-real-token'}).status_code == 401
