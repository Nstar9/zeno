"""The eval corpus, built from work customers already did.

Hand-labelling receipts does not scale and does not reflect what customers
upload. What does: every time someone corrects a field Zeno read, or confirms a
reading is right, they have labelled a real document for us.

The ledger already records both -- which model set each field, and which
person changed or verified it afterwards -- so harvesting is a read of history,
not a new habit anyone has to keep.

What counts as a label, and what does not:

  * **A field a person set after the model read the document** is labelled
    with the person's value. If the model had it right, the case says so; if
    it was wrong or missing, that is a miss worth studying.
  * **A receipt a person verified** labels every field the model filled in,
    because they looked and said it was right.
  * **A reading nobody checked is not truth.** Scoring the model against its
    own unreviewed output would measure nothing.
  * **A receipt typed by hand is not an extraction example** -- no model read
    it.

Cases point at receipts rather than copying documents, and they are rebuilt
from the ledger each time: a receipt that is deleted, or an account that is a
test account, drops out on the next harvest.
"""

from collections import Counter, defaultdict
from datetime import datetime

from utils.evaluation.corpus import LABELLED_FIELDS, CorpusError
from utils.evaluation.scoring import compare_field

#: Receipt column -> corpus field.
COLUMN_FIELDS = {
    'vendor_name': 'vendor',
    'amount': 'amount',
    'transaction_date': 'date',
    'category': 'category',
    'currency': 'currency',
    'tax_amount': 'tax_amount',
}
FIELD_COLUMNS = {field: column for column, field in COLUMN_FIELDS.items()}


def _current(receipt, field):
    value = getattr(receipt, FIELD_COLUMNS[field])
    if value in (None, ''):
        return None
    if field in ('amount', 'tax_amount'):
        return float(value)
    if field == 'date':
        return value.isoformat()
    return value


def harvest_eval_cases(include_test=False, now=None):
    """Rebuild the labelled cases from the ledger. Idempotent."""
    from models import db, EvalCase, LedgerEvent, Receipt, User
    from utils.ledger import ACTOR_CUSTOMER, ACTOR_MODEL, ACTOR_REVIEWER
    from utils.user_classification import signup_kind

    now = now or datetime.utcnow()
    people = (ACTOR_CUSTOMER, ACTOR_REVIEWER)

    events = LedgerEvent.query.filter(
        LedgerEvent.subject_type == 'receipt',
        LedgerEvent.field.in_(list(COLUMN_FIELDS) + ['extraction_confidence']),
        LedgerEvent.actor_kind.in_((ACTOR_MODEL, *people)),
    ).order_by(LedgerEvent.occurred_at.asc()).all()

    by_receipt = defaultdict(list)
    for event in events:
        by_receipt[event.subject_id].append(event)

    receipts = {
        r.id: r for r in Receipt.query.filter(Receipt.id.in_(list(by_receipt))).all()
    } if by_receipt else {}
    emails = {
        u.id: u.email for u in User.query.filter(User.id.in_({r.user_id for r in receipts.values()})).all()
    } if receipts else {}
    existing = {case.receipt_id: case for case in EvalCase.query.all()}

    kept, counts = set(), Counter()
    for receipt_id, history in by_receipt.items():
        receipt = receipts.get(receipt_id)
        if receipt is None or receipt.is_deleted or not receipt.image_url:
            continue
        if not include_test and signup_kind(emails.get(receipt.user_id)) == 'test':
            continue

        readings = [e for e in history if e.actor_kind == ACTOR_MODEL]
        if not readings:
            continue
        first_read = readings[0].occurred_at

        predicted, confidence, model = {}, None, None
        for event in readings:
            if event.field == 'extraction_confidence':
                if confidence is None and event.new_value is not None:
                    try:
                        confidence = float(event.new_value)
                    except ValueError:
                        pass
                continue
            predicted.setdefault(COLUMN_FIELDS[event.field], event.new_value)
            model = model or (event.detail or {}).get('model')

        labelled = {
            COLUMN_FIELDS[e.field] for e in history
            if e.actor_kind in people and e.field in COLUMN_FIELDS and e.occurred_at >= first_read
        }
        if receipt.is_verified:
            labelled |= set(predicted)

        expected = {f: _current(receipt, f) for f in labelled}
        expected = {f: v for f, v in expected.items() if v is not None}
        if not expected:
            continue

        prediction = {f: predicted.get(f) for f in LABELLED_FIELDS}
        prediction['confidence'] = confidence
        wrong = sorted(f for f, v in expected.items() if not compare_field(f, prediction.get(f), v)[0])
        source = EvalCase.SOURCE_CORRECTED if wrong else EvalCase.SOURCE_CONFIRMED

        case = existing.get(receipt_id)
        if case is None:
            case = EvalCase(receipt_id=receipt_id, user_id=receipt.user_id, harvested_at=now)
            db.session.add(case)
        case.expected = expected
        case.recorded_prediction = prediction
        case.corrected_fields = wrong
        case.source = source
        case.model = model
        case.updated_at = now

        kept.add(receipt_id)
        counts[source] += 1

    removed = 0
    for receipt_id, case in existing.items():
        if receipt_id not in kept:
            db.session.delete(case)
            removed += 1

    db.session.commit()
    return {
        'cases': len(kept),
        'corrected': counts[EvalCase.SOURCE_CORRECTED],
        'confirmed': counts[EvalCase.SOURCE_CONFIRMED],
        'removed': removed,
    }


def load_db_corpus(limit=None):
    """The harvested cases, in the same shape as a corpus file."""
    from models import EvalCase, Receipt

    query = (
        EvalCase.query.join(Receipt, Receipt.id == EvalCase.receipt_id)
        .filter(Receipt.is_deleted.is_(False))
        .order_by(EvalCase.harvested_at.asc(), EvalCase.id.asc())
        .with_entities(EvalCase, Receipt.image_url)
    )
    if limit:
        query = query.limit(limit)

    entries = [
        {
            'id': f'case-{case.id}',
            'expected': {k: v for k, v in (case.expected or {}).items() if k in LABELLED_FIELDS},
            'image': image_url,
            'text': None,
            'prediction': None,
            'recorded_prediction': case.recorded_prediction,
            'notes': case.source,
            'source': f'db:{case.id}',
        }
        for case, image_url in query.all()
    ]
    if not entries:
        raise CorpusError(
            'No labelled cases yet. They come from receipts customers correct or '
            'confirm; run `flask harvest-eval-cases` once some exist.'
        )
    return entries
