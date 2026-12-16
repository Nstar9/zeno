"""What Zeno asks a customer to close a month, and what an answer does.

A month's request is one list. It holds every open exception only the
customer can settle: a receipt only they have, a category only they know, a
deposit only they can name. Exceptions that fix themselves ("still reading")
and exceptions that need professional judgment are never put to them.

An answer does one of two things:

  * **changes the data** -- a receipt is attached, a category chosen, an
    amount typed. Detection then decides whether the exception is settled,
    exactly as it would for an edit made anywhere else in Zeno.
  * **explains** -- "parking meter, paid in cash". Nothing changes; the words
    go on the record for the reviewer, who decides whether they are enough.

The link in a message is a bearer token scoped to one month of one business.
It can answer that month's questions and nothing else: no receipts images, no
other months, no account.
"""

import hashlib
import re
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from utils.close import CloseError

#: How long a request link works. Long enough to survive a holiday; short
#: enough that an old email is not a standing key to someone's books.
LINK_LIFETIME = timedelta(days=45)

#: The fewest characters an explanation can be and still tell a reviewer
#: something. "cash" does not; "parking, cash" does.
MIN_EXPLANATION = 8
MAX_NOTE = 500

EVIDENCE = 'evidence'
CATEGORY = 'category'
FLOW = 'flow'
CONFIRM = 'confirm'
FIELDS = 'fields'
INVOICE = 'invoice'

#: exception kind -> how it is put to the customer. A kind that is not here is
#: never asked.
ASKS = {
    'missing_receipt': {
        'type': EVIDENCE,
        'question': 'Add the receipt for this charge.',
    },
    'missing_receipt_small': {
        'type': EVIDENCE,
        'question': 'Add the receipt, or say what this was for.',
    },
    'evidence_mismatch': {
        'type': EVIDENCE,
        'question': 'The receipt and the charge do not agree. Add the right receipt, or explain the difference.',
    },
    'uncategorized': {
        'type': CATEGORY,
        'question': 'What kind of expense is this?',
    },
    'vague_category': {
        'type': CATEGORY,
        'question': 'This is filed as "Other". Is there a better fit?',
    },
    'unconfirmed_income': {
        'type': FLOW,
        'question': 'Is this money business income?',
    },
    'invoice_match': {
        'type': INVOICE,
        'question': 'Which invoice does this deposit pay?',
    },
    'low_confidence': {
        'type': CONFIRM,
        'question': 'Zeno was not sure it read this receipt right. Is this correct?',
    },
    'missing_amount': {
        'type': FIELDS, 'fields': ('amount',),
        'question': 'How much was this?',
    },
    'missing_date': {
        'type': FIELDS, 'fields': ('date',),
        'question': 'What date was this?',
    },
    'unreadable': {
        'type': FIELDS, 'fields': ('vendor', 'amount', 'date'),
        'question': 'Zeno could not read this receipt. What does it say?',
    },
}

FLOW_CHOICES = (
    {'value': 'income', 'label': 'Yes, a client or customer paid me'},
    {'value': 'transfer', 'label': 'No, I moved my own money'},
    {'value': 'refund', 'label': 'No, it is a refund'},
    {'value': 'payroll', 'label': 'No, it is wages from a job'},
    {'value': 'other', 'label': 'No, something else (loan, gift, interest)'},
)

CURRENCY_SYMBOLS = {'USD': '$', 'INR': '₹', 'EUR': '€', 'GBP': '£', 'CAD': 'CA$', 'AUD': 'A$'}


class RequestGone(CloseError):
    """The link no longer works. Message is customer-safe."""

    code = 'REQUEST_GONE'


# --------------------------------------------------------------------------
# Tokens
# --------------------------------------------------------------------------

def hash_token(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def request_token(request):
    """The link token, for composing a message. Never logged, never returned by the API."""
    from utils.crypto import decrypt_token

    return decrypt_token(request.token_encrypted)


def find_request(token):
    from models import CloseRequest

    # Real tokens are 43 characters. Anything wildly longer is not one of
    # ours, and hashing attacker-sized input is a cost we need not pay.
    if not token or len(token) > 128:
        return None
    return CloseRequest.query.filter_by(token_hash=hash_token(token)).first()


def request_link(request):
    from flask import current_app

    frontend = current_app.config.get('FRONTEND_URL', 'https://zeno.example.com').rstrip('/')
    # In the fragment, so the token is never sent to a server or logged
    # (routes/close_requests explains).
    return f'{frontend}/request#{request_token(request)}'


# --------------------------------------------------------------------------
# Choices
# --------------------------------------------------------------------------

def category_choices(kind):
    from utils.tax import SCHEDULE_C_MAP

    names = list(SCHEDULE_C_MAP.keys())
    if kind == 'vague_category':
        # They already said "Other"; asking again with "Other" on offer
        # invites the same answer. They can still explain instead.
        names = [n for n in names if n != 'Other']
    return names


def invoice_choices(exception):
    """The invoices a deposit could be paying, from what detection found."""
    detail = (exception.detail if exception is not None else None) or {}
    choices = []
    for c in detail.get('candidates') or []:
        symbol = CURRENCY_SYMBOLS.get((detail.get('currency') or 'INR').upper(), '')
        tds = f', {symbol}{c["tds_withheld"]:,.2f} withheld as TDS' if c.get('tds_withheld') else ''
        choices.append({
            'value': c['invoice_id'],
            'label': f'{c["number"]} — {c["customer"]} ({symbol}{c["outstanding"]:,.2f} outstanding{tds})',
        })
    choices.append({'value': 'none', 'label': 'None of these — it is not an invoice payment'})
    return choices


def choices_for(kind, exception=None):
    ask = ASKS.get(kind) or {}
    if ask.get('type') == CATEGORY:
        return [{'value': c, 'label': c} for c in category_choices(kind)]
    if ask.get('type') == FLOW:
        return [dict(c) for c in FLOW_CHOICES]
    if ask.get('type') == INVOICE:
        return invoice_choices(exception)
    return []


def allowed_values(kind, exception=None):
    return {c['value'] for c in choices_for(kind, exception)}


# --------------------------------------------------------------------------
# Keeping the request in step with the month
# --------------------------------------------------------------------------

def subject_of(exception):
    """The receipt or bank transaction an exception is about, if it still exists."""
    from models import db, BankTransaction, Receipt

    model = {'receipt': Receipt, 'bank_transaction': BankTransaction}.get(exception.subject_type)
    if model is None:
        return None
    row = db.session.get(model, exception.subject_id)
    # Belt and braces: an exception always belongs to the same customer as
    # its subject. If that ever stopped being true, answering would write to
    # someone else's books.
    if row is None or row.user_id != exception.user_id:
        return None
    return row


def sync_request(period, now=None):
    """Bring a month's request in line with its open exceptions. Idempotent.

    Creates the request the first time there is something to ask. Adds items
    for new exceptions, settles items whose exception is gone, reopens items
    whose problem came back, and moves the request between open and
    satisfied. Returns the request, or None when there has never been anything
    to ask.
    """
    from models import db, ClosePeriod, CloseException, CloseRequest, CloseRequestItem
    from utils.crypto import encrypt_token
    from utils.ledger import ACTOR_AGENT, actor

    now = now or datetime.utcnow()
    request = CloseRequest.query.filter_by(close_period_id=period.id).first()

    with actor(ACTOR_AGENT, actor_id='chase-agent'):
        if period.status == ClosePeriod.STATUS_CLOSED:
            if request is not None and request.status != CloseRequest.STATUS_CLOSED:
                request.status = CloseRequest.STATUS_CLOSED
                db.session.commit()
            return request

        askable = [
            e for e in period.exceptions.filter_by(status=CloseException.STATUS_OPEN).all()
            if e.kind in ASKS
        ]

        if request is None:
            if not askable:
                return None
            token = secrets.token_urlsafe(32)
            request = CloseRequest(
                user_id=period.user_id, close_period_id=period.id,
                token_hash=hash_token(token), token_encrypted=encrypt_token(token),
                status=CloseRequest.STATUS_OPEN, expires_at=now + LINK_LIFETIME,
            )
            db.session.add(request)
            db.session.flush()

        items = {i.close_exception_id: i for i in request.items.all()}
        open_ids = set()
        for exception in askable:
            open_ids.add(exception.id)
            item = items.get(exception.id)
            if item is None:
                db.session.add(CloseRequestItem(
                    request_id=request.id, close_exception_id=exception.id,
                    user_id=period.user_id, kind=exception.kind,
                    status=CloseRequestItem.STATUS_OPEN,
                ))
            elif item.status == CloseRequestItem.STATUS_SETTLED:
                # The problem came back -- someone changed the data again.
                # Whatever they said last time answered a different question.
                item.status = CloseRequestItem.STATUS_OPEN

        for exception_id, item in items.items():
            if exception_id not in open_ids and item.status != CloseRequestItem.STATUS_SETTLED:
                item.status = CloseRequestItem.STATUS_SETTLED

        db.session.flush()
        waiting = request.items.filter_by(status=CloseRequestItem.STATUS_OPEN).count()

        if request.status in (CloseRequest.STATUS_OPEN, CloseRequest.STATUS_SATISFIED) \
                and request.expires_at <= now:
            request.status = CloseRequest.STATUS_EXPIRED
        elif request.status == CloseRequest.STATUS_SATISFIED and waiting:
            request.status = CloseRequest.STATUS_OPEN
            request.satisfied_at = None
        elif request.status == CloseRequest.STATUS_OPEN and not waiting:
            request.status = CloseRequest.STATUS_SATISFIED
            request.satisfied_at = now

        db.session.commit()
    return request


def ensure_answerable(request, now=None):
    from models import ClosePeriod, CloseRequest

    now = now or datetime.utcnow()
    if request.status == CloseRequest.STATUS_CLOSED or request.period.status == ClosePeriod.STATUS_CLOSED:
        raise RequestGone('Your reviewer has closed this month, so nothing more is needed.')
    if request.status == CloseRequest.STATUS_EXPIRED or request.expires_at <= now:
        raise RequestGone('This link has expired. Sign in to Zeno to see what is still needed.')


# --------------------------------------------------------------------------
# What the customer sees
# --------------------------------------------------------------------------

def _money_text(amount, currency):
    if amount is None:
        return None
    symbol = CURRENCY_SYMBOLS.get((currency or 'USD').upper())
    return f'{symbol}{amount:,.2f}' if symbol else f'{amount:,.2f} {currency}'


def _currency(subject):
    if subject is None:
        return 'USD'
    return getattr(subject, 'currency', None) or getattr(subject, 'iso_currency', None) or 'USD'


def public_response(response):
    """An answer as the customer may see it again. No storage keys."""
    if not response:
        return None
    shown = {k: v for k, v in response.items() if k in ('action', 'value', 'note', 'values')}
    if response.get('receipt_id'):
        shown['receipt_added'] = True
    return shown


def item_view(item):
    from models import CloseRequestItem

    exception = item.exception
    detail = exception.detail or {}
    ask = ASKS.get(item.kind, {})
    subject = subject_of(exception)
    currency = _currency(subject)
    proposal = item.proposal or None

    return {
        'id': str(item.id),
        'exception_id': str(item.close_exception_id),
        'kind': item.kind,
        'type': ask.get('type'),
        'status': item.status,
        'blocking': exception.severity == 'blocking',
        'question': ask.get('question', exception.message),
        'context': exception.message,
        'vendor': detail.get('vendor'),
        'amount': detail.get('amount'),
        'amount_text': _money_text(detail.get('amount'), currency),
        'receipt_amount_text': _money_text(detail.get('receipt_amount'), currency),
        'currency': currency,
        'date': detail.get('date'),
        'fields': list(ask.get('fields', ('vendor', 'amount', 'date') if ask.get('type') == CONFIRM else ())),
        'choices': choices_for(item.kind, exception),
        'proposal': {
            'value': proposal.get('value'),
            'reason': proposal.get('reason'),
            'source': proposal.get('source'),
            'confidence': proposal.get('confidence'),
        } if proposal else None,
        'response': public_response(item.response),
        'settled': item.status == CloseRequestItem.STATUS_SETTLED,
    }


def request_view(request):
    from models import db, CloseRequestItem, User

    order = {CloseRequestItem.STATUS_OPEN: 0, CloseRequestItem.STATUS_ANSWERED: 1,
             CloseRequestItem.STATUS_SETTLED: 2}
    items = sorted(
        request.items.all(),
        key=lambda i: (order.get(i.status, 3), i.exception.severity != 'blocking', i.created_at),
    )
    user = db.session.get(User, request.user_id)
    counts = {status: 0 for status in order}
    for item in items:
        counts[item.status] = counts.get(item.status, 0) + 1

    return {
        'month': request.period.period_start.strftime('%B %Y'),
        'first_name': ((user.full_name or '').split(' ')[0] or None) if user else None,
        'status': request.status,
        'period_status': request.period.status,
        'expires_at': request.expires_at.isoformat() + 'Z',
        'reminders_stopped': request.reminders_stopped_at is not None,
        'counts': counts,
        'items': [item_view(i) for i in items],
    }


# --------------------------------------------------------------------------
# Answers
# --------------------------------------------------------------------------

def _clean_note(raw):
    from utils.pii import mask_card_numbers

    return mask_card_numbers(re.sub(r'\s+', ' ', str(raw or '')).strip())[:MAX_NOTE]


def _parse_amount(raw):
    try:
        value = Decimal(str(raw).replace(',', '').strip())
    except (InvalidOperation, AttributeError):
        raise CloseError('Enter the amount as a number, like 42.50.')
    if not value.is_finite() or value <= 0 or value >= Decimal('100000000'):
        raise CloseError('Enter the amount as a number, like 42.50.')
    return value.quantize(Decimal('0.01'))


def _parse_date(raw, today=None):
    today = today or date.today()
    try:
        value = datetime.strptime(str(raw).strip()[:10], '%Y-%m-%d').date()
    except (TypeError, ValueError):
        raise CloseError('Enter the date as it appears on the receipt.')
    if value > today or value.year < 2000:
        raise CloseError('That date does not look right. Check the receipt.')
    return value


def _apply_fields(receipt, values, required):
    from utils.pii import mask_card_numbers

    values = values or {}
    missing = [f for f in required if not str(values.get(f) or '').strip()]
    if missing:
        raise CloseError(f'Add the {" and ".join(missing)} to continue.')
    if not any(str(values.get(f) or '').strip() for f in ('vendor', 'amount', 'date')):
        raise CloseError('Change at least one detail, or confirm it is right.')

    # Every value is checked before any is applied, so a bad date cannot
    # leave a half-changed receipt behind it.
    parsed = {}
    if str(values.get('vendor') or '').strip():
        parsed['vendor_name'] = mask_card_numbers(str(values['vendor']).strip())[:255]
    if str(values.get('amount') or '').strip():
        parsed['amount'] = _parse_amount(values['amount'])
    if str(values.get('date') or '').strip():
        parsed['transaction_date'] = _parse_date(values['date'])

    for field, value in parsed.items():
        setattr(receipt, field, value)
    # They typed or confirmed what the document says. The model's doubt no
    # longer applies.
    receipt.is_verified = True
    return {
        {'vendor_name': 'vendor', 'amount': 'amount', 'transaction_date': 'date'}[field]:
            value.isoformat() if hasattr(value, 'isoformat') else str(value)
        for field, value in parsed.items()
    }


def answer_item(item, payload, customer_id, now=None):
    """Apply one answer from the customer. Raises CloseError with a message for them."""
    from models import db, CloseRequestItem
    from utils.close import refresh_exceptions

    now = now or datetime.utcnow()
    request = item.request
    ensure_answerable(request, now)
    if item.status == CloseRequestItem.STATUS_SETTLED:
        raise CloseError('This one is already sorted. Nothing more is needed.')

    payload = payload or {}
    ask = ASKS.get(item.kind) or {}
    kind = ask.get('type')
    action = str(payload.get('action') or '').strip()
    exception = item.exception
    subject = subject_of(exception)
    if subject is None:
        raise CloseError('This item has changed since Zeno asked. Refresh to see the latest.')

    try:
        _apply_answer(item, kind, ask, action, subject, payload, customer_id, now)
    except CloseError:
        # Nothing half-applied survives a refused answer, whoever called this.
        db.session.rollback()
        raise

    refresh_exceptions(request.period)
    sync_request(request.period, now)
    return item


def _apply_answer(item, kind, ask, action, subject, payload, customer_id, now):
    from models import db, CloseRequestItem
    from utils.income import set_flow_type
    from utils.ledger import ACTOR_CUSTOMER, actor

    with actor(ACTOR_CUSTOMER, actor_id=customer_id,
               detail={'via': 'close_request', 'item_id': str(item.id),
                       'proposal': item.proposal or None},
               reason='Answered Zeno\'s question for the month'):
        if action == 'explain':
            note = _clean_note(payload.get('note'))
            if len(note) < MIN_EXPLANATION:
                raise CloseError('Add a few words so your reviewer understands.')
            response = {'action': 'explain', 'note': note}

        elif kind == CATEGORY and action == 'category':
            value = payload.get('value')
            if value not in allowed_values(item.kind):
                raise CloseError('Choose one of the categories shown.')
            subject.category = value
            response = {'action': 'category', 'value': value}

        elif kind == FLOW and action == 'flow':
            value = payload.get('value')
            if value not in allowed_values(item.kind):
                raise CloseError('Choose one of the options shown.')
            set_flow_type(subject, value)
            response = {'action': 'flow', 'value': value}

        elif kind == INVOICE and action == 'invoice':
            import uuid as _uuid

            from models import Invoice
            from utils.invoices import InvoiceError, dismiss_match, match_transaction

            value = payload.get('value')
            if value not in allowed_values(item.kind, item.exception):
                raise CloseError('Choose one of the invoices shown, or say it is none of them.')
            if value == 'none':
                dismiss_match(subject)
            else:
                invoice = db.session.get(Invoice, _uuid.UUID(value))
                if invoice is None or invoice.user_id != subject.user_id:
                    raise CloseError('That invoice is no longer open. Refresh to see the latest.')
                try:
                    match_transaction(subject, invoice, customer_id)
                except InvoiceError as e:
                    raise CloseError(str(e))
            response = {'action': 'invoice', 'value': value}

        elif kind == CONFIRM and action == 'confirm':
            subject.is_verified = True
            response = {'action': 'confirm'}

        elif kind in (CONFIRM, FIELDS) and action == 'fields':
            applied = _apply_fields(subject, payload.get('values'), ask.get('fields', ()))
            response = {'action': 'fields', 'values': applied}

        else:
            raise CloseError('That answer does not fit this question.')

        item.response = response
        item.responded_at = now
        item.status = CloseRequestItem.STATUS_ANSWERED
        db.session.commit()


def attach_evidence(item, file, customer_id, now=None):
    """Store a receipt the customer sent for a specific charge, and link the two.

    The receipt is pre-dated to the charge so it lands in the month being
    closed, and linked because the customer said which charge it is for. The
    amount and vendor are left for extraction to read from the document --
    that reading is what shows whether it really is the right receipt.
    """
    from models import db, CloseRequestItem, Receipt, User
    from utils.close import refresh_exceptions
    from utils.ledger import ACTOR_CUSTOMER, actor
    from utils.receipt_tasks import queue_extraction
    from utils.storage import ALLOWED_EXTENSIONS, StorageError, upload_receipt

    now = now or datetime.utcnow()
    request = item.request
    ensure_answerable(request, now)
    if item.status == CloseRequestItem.STATUS_SETTLED:
        raise CloseError('This one is already sorted. Nothing more is needed.')
    if ASKS.get(item.kind, {}).get('type') != EVIDENCE:
        raise CloseError('This question does not need a receipt.')

    transaction = subject_of(item.exception)
    if transaction is None or item.exception.subject_type != 'bank_transaction':
        raise CloseError('This item has changed since Zeno asked. Refresh to see the latest.')

    filename = getattr(file, 'filename', '') or ''
    if '.' not in filename or filename.rsplit('.', 1)[1].lower() not in ALLOWED_EXTENSIONS:
        raise StorageError('unsupported file type')

    user = db.session.get(User, request.user_id)
    key = upload_receipt(file, user.id)

    with actor(ACTOR_CUSTOMER, actor_id=customer_id,
               detail={'via': 'close_request', 'item_id': str(item.id)},
               reason='Sent the receipt for a charge Zeno asked about'):
        receipt = Receipt(
            user_id=user.id, image_url=key,
            processing_status=Receipt.STATUS_PENDING, is_verified=False,
            currency=(transaction.iso_currency or 'USD')[:3],
            transaction_date=transaction.date,
            notes='Sent in reply to Zeno\'s request for the month.',
        )
        db.session.add(receipt)
        db.session.flush()

        transaction.matched_receipt_id = receipt.id
        transaction.match_status = 'matched'
        transaction.match_confidence = None   # a person linked these, not a score

        item.response = {'action': 'receipt', 'receipt_id': str(receipt.id)}
        item.responded_at = now
        item.status = CloseRequestItem.STATUS_ANSWERED
        db.session.commit()
        receipt_id = receipt.id

    # After the commit, so the worker finds the row.
    queue_extraction(receipt_id)

    refresh_exceptions(request.period)
    sync_request(request.period, now)
    return item


def stop_reminders(request, now=None):
    """The customer asked for no more messages this month. Answering still works."""
    from models import db

    if request.reminders_stopped_at is None:
        request.reminders_stopped_at = now or datetime.utcnow()
        db.session.commit()
    return request
