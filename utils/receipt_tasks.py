"""The evidence pipeline's handlers.

One task today: read a stored receipt document and fill in what it says.

Two properties are non-negotiable (docs/ARCHITECTURE.md §2):

**Idempotent.** The same task may arrive more than once -- a Cloud Tasks
retry, a duplicated delivery, a customer double-tapping upload. Running it
twice must leave the same result as running it once, and must never overwrite
something a human has since corrected.

**At-least-once, not at-most-once.** Processing a receipt twice is
recoverable. Losing one is not. So the handler raises on transient failure and
lets the queue retry, rather than swallowing the error to look tidy.
"""

import uuid
from datetime import datetime

from flask import current_app

from utils.tasks import task

EXTRACT_RECEIPT = 'extract_receipt'

#: How the extractor names a field, and how the model does. The extractor
#: returns 'vendor' and 'date'; the model calls them vendor_name and
#: transaction_date. Mapping them here keeps the extractor free to change
#: without a migration.
FIELD_MAP = {
    'vendor': 'vendor_name',
    'amount': 'amount',
    'currency': 'currency',
    'date': 'transaction_date',
    'category': 'category',
    'tax_amount': 'tax_amount',
    'tax_id': 'supplier_tax_id',
    'invoice_number': 'invoice_number',
}

@task(EXTRACT_RECEIPT)
def extract_receipt(payload):
    """Read a stored receipt document and fill in what it says.

    Payload: {"receipt_id": "<uuid>"}
    """
    from models import db, Receipt

    receipt_id = (payload or {}).get('receipt_id')
    if not receipt_id:
        # An unroutable task. Raising would retry it five times to no purpose.
        current_app.logger.error('extract_receipt called with no receipt_id')
        return

    try:
        receipt = db.session.get(Receipt, uuid.UUID(str(receipt_id)))
    except (ValueError, TypeError):
        current_app.logger.error(f'extract_receipt: malformed id {receipt_id!r}')
        return

    if receipt is None or receipt.is_deleted:
        # Deleted between upload and processing. Not an error.
        current_app.logger.info(f'extract_receipt: {receipt_id} is gone; nothing to do')
        return

    # Idempotency: a completed receipt stays completed. This is what makes a
    # duplicate delivery harmless.
    if receipt.processing_status == Receipt.STATUS_COMPLETE:
        current_app.logger.info(f'extract_receipt: {receipt_id} already complete')
        return

    if not receipt.image_url:
        _finish(db, receipt, Receipt.STATUS_COMPLETE)
        return

    receipt.processing_status = Receipt.STATUS_PROCESSING
    db.session.commit()

    try:
        from utils.ai_extractor import extract_receipt_data

        extracted = extract_receipt_data(receipt.image_url)
    except Exception as exc:
        # Transient by assumption: a model timeout, a rate limit, a blip. Mark
        # it and re-raise so the queue retries with backoff. On the final
        # attempt the queue gives up and the row stays 'failed', which is
        # visible to the customer and to us.
        receipt.processing_status = Receipt.STATUS_FAILED
        receipt.processing_error = str(exc)[:500]
        # A failed reading still cost something. Unmeasured failures are how
        # cost per document looks better than it is.
        _record_model_calls(db, receipt, getattr(exc, 'calls', None))
        db.session.commit()
        current_app.logger.warning(f'extraction failed for {receipt_id}: {exc}')
        raise

    # Attributed to the model, with what it claimed, so a later reader can
    # see not just what Zeno decided but how sure it was when it decided.
    from utils.ledger import ACTOR_MODEL, actor

    extracted = dict(extracted or {})
    meta = extracted.pop('_meta', None) or {}
    _record_model_calls(db, receipt, meta.get('calls'))

    with actor(
        ACTOR_MODEL,
        actor_id='receipt-extractor',
        detail={
            'confidence': extracted.get('confidence'),
            'model': meta.get('model'),
            'route': meta.get('route'),
            'escalated_because': meta.get('escalated_because') or None,
        },
        reason='Read from the uploaded document',
    ):
        _apply(receipt, extracted)
        _finish(db, receipt, Receipt.STATUS_COMPLETE)
    current_app.logger.info(f'extracted {receipt_id}')


def _record_model_calls(db, receipt, calls):
    from utils.model_costs import PURPOSE_RECEIPT, add_calls

    add_calls(db.session, calls, PURPOSE_RECEIPT, user_id=receipt.user_id,
              subject_type='receipt', subject_id=receipt.id)


def _apply(receipt, extracted):
    """Fill empty fields only.

    If a customer edited the vendor while extraction was still queued, their
    value wins. A model's guess never overwrites a person's correction, which
    is also what makes re-running this task harmless.
    """
    from datetime import date as date_cls

    from utils.pii import mask_card_numbers

    for source, field in FIELD_MAP.items():
        value = extracted.get(source)
        if value in (None, ''):
            continue
        current = getattr(receipt, field)
        if field == 'currency' and current == 'USD':
            current = None  # the column default, not a customer's choice
        if current not in (None, ''):
            continue  # already set, by a human or a previous run

        if field == 'transaction_date':
            value = _parse_date(value)
            if value is None:
                continue
        elif field == 'vendor_name':
            # The model reads whatever is printed on the receipt, which can
            # include card digits. Mask before it reaches the database.
            value = mask_card_numbers(str(value))[:255]
        elif field == 'currency':
            value = str(value).upper()[:3]

        setattr(receipt, field, value)

    if receipt.extraction_confidence is None:
        confidence = extracted.get('confidence')
        if confidence is not None:
            try:
                receipt.extraction_confidence = round(float(confidence), 2)
            except (TypeError, ValueError):
                pass


def _parse_date(value):
    """Accept a date, a datetime, or an ISO string. Reject anything else.

    A bad date is left empty rather than guessed at today's date: an invented
    transaction date lands a deduction in the wrong tax year, and a blank
    field the customer fills in is much better than a wrong one they trust.
    """
    from datetime import date as date_cls, datetime as datetime_cls

    if isinstance(value, date_cls) and not isinstance(value, datetime_cls):
        return value
    if isinstance(value, datetime_cls):
        return value.date()
    try:
        return datetime_cls.strptime(str(value)[:10], '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return None


def _finish(db, receipt, status):
    receipt.processing_status = status
    receipt.processing_error = None
    receipt.processed_at = datetime.utcnow()
    db.session.commit()


def queue_extraction(receipt_id):
    """Queue extraction for a receipt, and never fail the caller for it.

    An upload that succeeded must not be reported as a failure because the
    queue was briefly unavailable. The receipt is stored, the row exists, and
    the status stays 'pending' -- a sweep can pick it up later.
    """
    from utils.tasks import TaskError, enqueue

    try:
        enqueue(EXTRACT_RECEIPT, {'receipt_id': str(receipt_id)})
        return True
    except TaskError as exc:
        current_app.logger.error(f'could not queue extraction for {receipt_id}: {exc}')
        return False
    except Exception as exc:
        current_app.logger.error(f'could not queue extraction for {receipt_id}: {exc}')
        return False
