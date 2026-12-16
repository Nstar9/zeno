"""The monthly close.

Closing a month means being able to say, and prove: every transaction is
captured, categorised, backed by evidence where the law expects it, and income
is separated from everything that merely looks like income. Then a reviewer
signs, and the reviewed numbers stop moving.

Four decisions shape this module.

**Exceptions are detected, never typed in.** A person cannot create or
"resolve" one by hand. An exception ends only when the data is actually fixed
(detection stops seeing it) or when a reviewer waives it with a written reason.
A manual resolve button is exactly how a month gets signed off over a problem
nobody fixed.

**Detection is idempotent.** Running it twice produces the same rows, reopens
anything that came back, and never touches a human's waiver.

**A closed month is locked, and the lock is enforced at flush time** --
the same place the ledger listens -- so no route can forget it. What is
locked is what was reviewed: changing or deleting a transaction that already
sat in a closed month fails. A *new* document that lands in a closed month is
allowed, because refusing it would lose a customer's evidence; the ledger
records it after the close, and the period reports it as a late change.

**Time per close is the company's number.** It is measured from the ledger --
the actions reviewers actually took -- not from a timer anyone has to
remember to start.
"""

import calendar
from datetime import date, datetime, timedelta

#: The IRS generally expects documentary evidence for business expenses of
#: $75 or more (lodging always). Below that, a missing receipt is worth
#: fixing but should not block a close.
RECEIPT_REQUIRED_AT = 75.00

LOW_CONFIDENCE = 0.70

#: A receipt linked to a charge should say roughly what the charge says. Within
#: this, the difference is rounding or a currency conversion.
MATCH_TOLERANCE = 0.02
#: Beyond this, it is probably the wrong receipt rather than a tip.
MISMATCH_BLOCKING_AT = 0.30

#: For estimating active reviewer time: a gap longer than this between two
#: actions is treated as a break, not as work.
IDLE_CUTOFF_SECONDS = 300
#: The minimum a single deliberate action is assumed to take.
SECONDS_PER_ACTION = 30

BLOCKING = 'blocking'
WARNING = 'warning'


class CloseError(Exception):
    """A close operation that is not allowed. Message is customer-safe."""


class PeriodLockedError(CloseError):
    """A change to a transaction inside a closed month."""

    code = 'PERIOD_CLOSED'


# --------------------------------------------------------------------------
# Periods
# --------------------------------------------------------------------------

def month_bounds(year, month):
    if not 1 <= int(month) <= 12:
        raise CloseError('Month must be between 1 and 12.')
    last = calendar.monthrange(int(year), int(month))[1]
    return date(int(year), int(month), 1), date(int(year), int(month), last)


def open_period(user_id, year, month, today=None):
    """Get or create the close for one month, then refresh its exceptions.

    A future month cannot be opened: there is nothing in it to close, and an
    empty period that later fills up would look deceptively clean.
    """
    from models import db, ClosePeriod

    today = today or date.today()
    start, end = month_bounds(year, month)
    if start > today:
        raise CloseError('That month has not started yet.')

    period = ClosePeriod.query.filter_by(user_id=user_id, period_start=start).first()
    if period is None:
        period = ClosePeriod(
            user_id=user_id, period_start=start, period_end=end,
            status=ClosePeriod.STATUS_OPEN,
        )
        db.session.add(period)
        db.session.commit()

    if period.status != ClosePeriod.STATUS_CLOSED:
        refresh_exceptions(period)
    return period


def closed_ranges(user_id):
    """Every closed month for a user, as (start, end) pairs.

    For bulk operations -- classification, matching, sync -- that touch many
    rows at once and must step around closed months rather than trip the lock
    on the first one. Fetched once per operation, not once per row.
    """
    from models import ClosePeriod

    return [
        (p.period_start, p.period_end)
        for p in ClosePeriod.query.filter_by(
            user_id=user_id, status=ClosePeriod.STATUS_CLOSED
        ).all()
    ]


def in_closed_range(ranges, on_date):
    return on_date is not None and any(start <= on_date <= end for start, end in ranges)


def closed_period_covering(user_id, on_date, session=None):
    """The closed period that contains a date, if any."""
    from models import ClosePeriod

    if on_date is None or user_id is None:
        return None
    query = (session.query(ClosePeriod) if session is not None else ClosePeriod.query)
    return query.filter(
        ClosePeriod.user_id == user_id,
        ClosePeriod.status == ClosePeriod.STATUS_CLOSED,
        ClosePeriod.period_start <= on_date,
        ClosePeriod.period_end >= on_date,
    ).first()


# --------------------------------------------------------------------------
# Detection
# --------------------------------------------------------------------------

def _money(value):
    return float(value) if value is not None else None


def detect_exceptions(user_id, start, end):
    """Everything standing between this month and a clean close.

    Returns plain dicts keyed by (kind, subject_type, subject_id). Reads only;
    writing is refresh_exceptions' job.
    """
    from models import BankTransaction, InvoicePayment, Receipt
    from utils.income import COUNTS_AS_BUSINESS_INCOME
    from utils.invoices import CANDIDATE_AT, deposit_candidates, open_invoices, overdue_invoices

    found = []

    def add(kind, severity, subject_type, subject_id, message, **detail):
        found.append({
            'kind': kind, 'severity': severity,
            'subject_type': subject_type, 'subject_id': subject_id,
            'message': message[:255], 'detail': detail,
        })

    receipts = Receipt.query.filter(
        Receipt.user_id == user_id,
        Receipt.is_deleted.is_(False),
        Receipt.transaction_date >= start,
        Receipt.transaction_date <= end,
    ).all()

    for r in receipts:
        shown = dict(vendor=r.vendor_name, amount=_money(r.amount),
                     date=r.transaction_date.isoformat() if r.transaction_date else None)

        if r.processing_status in (Receipt.STATUS_PENDING, Receipt.STATUS_PROCESSING):
            # Not an error, but nothing about this receipt can be trusted yet.
            add('still_reading', BLOCKING, 'receipt', r.id,
                'Zeno is still reading this receipt.', **shown)
            continue

        if r.processing_status == Receipt.STATUS_FAILED:
            add('unreadable', BLOCKING, 'receipt', r.id,
                'This receipt could not be read. Enter its details by hand.', **shown)

        if r.amount is None:
            add('missing_amount', BLOCKING, 'receipt', r.id,
                'This receipt has no amount.', **shown)

        if not (r.category or '').strip():
            add('uncategorized', BLOCKING, 'receipt', r.id,
                'This expense has no category, so it maps to no Schedule C line.', **shown)
        elif r.category == 'Other':
            add('vague_category', WARNING, 'receipt', r.id,
                'Filed as "Other". A specific category is easier to defend.', **shown)

        confidence = _money(r.extraction_confidence)
        if (not r.is_verified and confidence is not None and confidence < LOW_CONFIDENCE
                and r.processing_status == Receipt.STATUS_COMPLETE):
            add('low_confidence', WARNING, 'receipt', r.id,
                f'Zeno was only {round(confidence * 100)}% sure reading this. Worth a check.',
                confidence=confidence, **shown)

    # A receipt with no date cannot belong to any month, which means it
    # silently belongs to none. Surface it in the month it arrived.
    undated = Receipt.query.filter(
        Receipt.user_id == user_id,
        Receipt.is_deleted.is_(False),
        Receipt.transaction_date.is_(None),
        Receipt.processing_status.notin_((Receipt.STATUS_PENDING, Receipt.STATUS_PROCESSING)),
        Receipt.created_at >= datetime.combine(start, datetime.min.time()),
        Receipt.created_at < datetime.combine(end + timedelta(days=1), datetime.min.time()),
    ).all()
    for r in undated:
        add('missing_date', BLOCKING, 'receipt', r.id,
            'This receipt has no date, so it is not counted in any month.',
            vendor=r.vendor_name, amount=_money(r.amount), date=None)

    transactions = BankTransaction.query.filter(
        BankTransaction.user_id == user_id,
        BankTransaction.date >= start,
        BankTransaction.date <= end,
        BankTransaction.pending.is_(False),
    ).all()

    # Deposits already tied to an invoice are settled income; the others are
    # held against the open invoices to see whether one fits.
    invoice_paid = {
        p.bank_transaction_id for p in InvoicePayment.query.filter_by(user_id=user_id).all()
        if p.bank_transaction_id
    }
    invoices = open_invoices(user_id)

    linked_ids = {t.matched_receipt_id for t in transactions if t.matched_receipt_id}
    linked = {
        r.id: r for r in Receipt.query.filter(Receipt.id.in_(linked_ids)).all()
    } if linked_ids else {}

    for t in transactions:
        amount = _money(t.amount) or 0.0
        shown = dict(vendor=t.merchant_name or t.name, amount=abs(amount),
                     date=t.date.isoformat() if t.date else None)

        evidence = linked.get(t.matched_receipt_id) if t.matched_receipt_id else None
        if evidence is not None and evidence.is_deleted:
            evidence = None
        # A link to a receipt that has since been deleted documents nothing.
        evidence_gone = bool(t.match_status == 'matched' and t.matched_receipt_id and evidence is None)

        if amount > 0 and evidence is not None and t.match_status == 'matched':
            mismatch = _evidence_mismatch(t, evidence)
            if mismatch:
                add('evidence_mismatch', mismatch['severity'], 'bank_transaction', t.id,
                    mismatch['message'], receipt_amount=mismatch['receipt_amount'],
                    receipt_id=str(evidence.id), **shown)

        elif amount > 0 and (t.match_status == 'unmatched' or evidence_gone):
            if amount >= RECEIPT_REQUIRED_AT:
                add('missing_receipt', BLOCKING, 'bank_transaction', t.id,
                    'A charge of $75 or more with no receipt behind it.', **shown)
            else:
                add('missing_receipt_small', WARNING, 'bank_transaction', t.id,
                    'A small charge with no receipt.', **shown)

        elif amount < 0:
            if t.id in invoice_paid:
                continue        # an invoice says whose money this is
            flow = t.flow_type or 'income'
            confidence = _money(t.flow_confidence)
            unsure = t.flow_source != 'user' and (confidence is None or confidence < LOW_CONFIDENCE)
            candidates = []
            if invoices and t.invoice_match_status is None and not (t.flow_source == 'user' and flow != 'income'):
                candidates = [c for c in deposit_candidates(t, invoices) if c['confidence'] >= CANDIDATE_AT]
            if candidates:
                best = candidates[0]
                # Blocking when the deposit is otherwise unexplained: settling
                # it settles the income question too. A warning when Zeno
                # already believes it is income and only the invoice is open.
                add('invoice_match', BLOCKING if unsure else WARNING, 'bank_transaction', t.id,
                    f'Looks like a payment for invoice {best["number"]} from {best["customer"]}.',
                    candidates=[{k: v for k, v in c.items() if k != 'invoice'} for c in candidates[:5]],
                    reason=t.flow_reason, **shown)
            elif flow in COUNTS_AS_BUSINESS_INCOME and unsure:
                add('unconfirmed_income', BLOCKING, 'bank_transaction', t.id,
                    'Counted as income, but Zeno is not sure it is.',
                    reason=t.flow_reason, **shown)

    # Money owed to the business past its date. Not the customer's to fix
    # from inside Zeno, so it is never asked -- but a reviewer closing the
    # month should see it, and it is what the chase is for.
    for inv in overdue_invoices(user_id, end):
        if inv.due_date < start - timedelta(days=90):
            continue        # old enough to have been seen in earlier months
        days = (end - inv.due_date).days
        add('invoice_overdue', WARNING, 'invoice', inv.id,
            f'Invoice {inv.number} to {inv.customer.name} is {days} day{"s" if days != 1 else ""} past due.',
            vendor=inv.customer.name, amount=inv.outstanding, date=inv.due_date.isoformat(),
            number=inv.number, currency=inv.currency)

    return found


def _evidence_mismatch(transaction, receipt):
    """How far a linked receipt disagrees with its charge, if it matters.

    Silent while the receipt is still being read or has no amount -- other
    checks already say so -- and when the two are in different currencies,
    where the amounts are not comparable without a rate we do not have.
    """
    from models import Receipt

    if receipt.processing_status in (Receipt.STATUS_PENDING, Receipt.STATUS_PROCESSING):
        return None
    if receipt.amount is None:
        return None
    if (receipt.currency or 'USD').upper() != (transaction.iso_currency or 'USD').upper():
        return None

    charge = abs(float(transaction.amount))
    stated = float(receipt.amount)
    if charge == 0:
        return None
    gap = abs(stated - charge) / charge
    if gap <= MATCH_TOLERANCE:
        return None
    return {
        'severity': BLOCKING if gap > MISMATCH_BLOCKING_AT else WARNING,
        'message': f'The receipt says {stated:,.2f} but the charge was {charge:,.2f}.',
        'receipt_amount': stated,
    }


def refresh_exceptions(period, now=None):
    """Bring a period's exceptions in line with the data. Idempotent.

    Exactly four transitions:
      found, never seen        -> open
      found, previously resolved -> open again (the problem came back)
      not found, currently open  -> resolved (the data was fixed)
      waived                     -> untouched, found or not (a person decided)
    """
    from models import db, ClosePeriod, CloseException
    from utils.ledger import ACTOR_SYSTEM, actor

    if period.status == ClosePeriod.STATUS_CLOSED:
        return period      # a closed month's findings are frozen with it

    now = now or datetime.utcnow()
    detected = {
        (d['kind'], d['subject_type'], d['subject_id']): d
        for d in detect_exceptions(period.user_id, period.period_start, period.period_end)
    }
    existing = {
        (e.kind, e.subject_type, e.subject_id): e for e in period.exceptions.all()
    }

    with actor(ACTOR_SYSTEM, actor_id='close-detector'):
        for key, found in detected.items():
            row = existing.get(key)
            if row is None:
                db.session.add(CloseException(
                    close_period_id=period.id, user_id=period.user_id,
                    kind=found['kind'], severity=found['severity'],
                    subject_type=found['subject_type'], subject_id=found['subject_id'],
                    status=CloseException.STATUS_OPEN,
                    message=found['message'], detail=found['detail'],
                ))
            elif row.status == CloseException.STATUS_RESOLVED:
                row.status = CloseException.STATUS_OPEN
                row.resolution_note = None
                row.resolved_by = None
                row.resolved_at = None
                row.detail = found['detail']
            elif row.status == CloseException.STATUS_OPEN and row.detail != found['detail']:
                row.detail = found['detail']        # keep what is shown current

        for key, row in existing.items():
            if key not in detected and row.status == CloseException.STATUS_OPEN:
                row.status = CloseException.STATUS_RESOLVED
                row.resolved_by = 'close-detector'
                row.resolved_at = now
                row.resolution_note = 'The underlying data was fixed.'

        db.session.commit()
    return period


# --------------------------------------------------------------------------
# People acting on a close
# --------------------------------------------------------------------------

def waive_exception(exception, reviewer_id, note):
    """Accept an exception as it is. Only a reviewer, only with a reason.

    A waiver is a professional judgment that will be read later by an
    accountant or an auditor, so a blank or token note is refused.
    """
    from models import db, ClosePeriod, CloseException
    from utils.ledger import ACTOR_REVIEWER, actor

    note = (note or '').strip()
    if len(note) < 10:
        raise CloseError('Say why this is being accepted -- at least a short sentence.')
    if exception.period.status == ClosePeriod.STATUS_CLOSED:
        raise CloseError('This month is closed. Reopen it to change anything.')
    if exception.status != CloseException.STATUS_OPEN:
        raise CloseError('Only an open exception can be waived.')

    with actor(ACTOR_REVIEWER, actor_id=reviewer_id, reason=note[:255]):
        exception.status = CloseException.STATUS_WAIVED
        exception.resolution_note = note
        exception.resolved_by = str(reviewer_id)
        exception.resolved_at = datetime.utcnow()
        db.session.commit()
    return exception


def submit_for_review(period, actor_kind, actor_id):
    from models import db, ClosePeriod
    from utils.ledger import actor

    if period.status == ClosePeriod.STATUS_CLOSED:
        raise CloseError('This month is already closed.')

    refresh_exceptions(period)
    with actor(actor_kind, actor_id=actor_id):
        period.status = ClosePeriod.STATUS_IN_REVIEW
        period.submitted_at = period.submitted_at or datetime.utcnow()
        db.session.commit()
    return period


def blocking_open(period):
    from models import CloseException

    return period.exceptions.filter_by(
        status=CloseException.STATUS_OPEN, severity=BLOCKING
    ).count()


def sign_off(period, reviewer_id, today=None):
    """Close the month. Refuses unless it is genuinely closeable."""
    from models import db, ClosePeriod, CloseException
    from utils.ledger import ACTOR_REVIEWER, actor

    today = today or date.today()
    if period.status == ClosePeriod.STATUS_CLOSED:
        raise CloseError('This month is already closed.')
    if period.period_end >= today:
        # Transactions can still arrive for a month that has not ended.
        raise CloseError('A month can only be closed after it ends.')

    refresh_exceptions(period)
    remaining = blocking_open(period)
    if remaining:
        raise CloseError(
            f'{remaining} blocking item{"s" if remaining != 1 else ""} still open. '
            'Fix the data or waive each with a reason.'
        )

    warnings_open = period.exceptions.filter_by(
        status=CloseException.STATUS_OPEN, severity=WARNING
    ).count()
    waived = period.exceptions.filter_by(status=CloseException.STATUS_WAIVED).count()

    with actor(ACTOR_REVIEWER, actor_id=reviewer_id, reason='Month signed off'):
        period.snapshot = {
            **period_totals(period.user_id, period.period_start, period.period_end),
            'warnings_accepted': warnings_open,
            'exceptions_waived': waived,
            'signed_off_by': str(reviewer_id),
            'signed_off_at': datetime.utcnow().isoformat() + 'Z',
        }
        period.status = ClosePeriod.STATUS_CLOSED
        period.closed_at = datetime.utcnow()
        period.closed_by = str(reviewer_id)
        db.session.commit()
    return period


def reopen(period, reviewer_id, reason):
    """Unlock a closed month. Deliberate, reasoned, and on the record.

    The previous snapshot is not thrown away: the ledger captured it when it
    was set, and captures this change too.
    """
    from models import db, ClosePeriod
    from utils.ledger import ACTOR_REVIEWER, actor

    reason = (reason or '').strip()
    if period.status != ClosePeriod.STATUS_CLOSED:
        raise CloseError('Only a closed month can be reopened.')
    if len(reason) < 10:
        raise CloseError('Say why this month is being reopened.')

    with actor(ACTOR_REVIEWER, actor_id=reviewer_id, reason=reason[:255]):
        period.status = ClosePeriod.STATUS_OPEN
        period.closed_at = None
        period.closed_by = None
        period.reopened_count = (period.reopened_count or 0) + 1
        db.session.commit()

    refresh_exceptions(period)
    return period


# --------------------------------------------------------------------------
# Numbers
# --------------------------------------------------------------------------

def period_totals(user_id, start, end):
    """The month in figures, computed the same way everywhere else does."""
    from models import BankTransaction, Receipt
    from utils.income import COUNTS_AS_BUSINESS_INCOME
    from utils.tax import jurisdiction_for, rule_for_category

    jurisdiction = jurisdiction_for(user_id)
    receipts = Receipt.query.filter(
        Receipt.user_id == user_id, Receipt.is_deleted.is_(False),
        Receipt.transaction_date >= start, Receipt.transaction_date <= end,
        Receipt.amount.isnot(None),
    ).all()
    expenses = sum(float(r.amount) for r in receipts)
    deductible = sum(float(r.amount) * rule_for_category(r.category, jurisdiction)['deductible'] for r in receipts)

    inflows = BankTransaction.query.filter(
        BankTransaction.user_id == user_id,
        BankTransaction.date >= start, BankTransaction.date <= end,
        BankTransaction.amount < 0,
    ).all()
    income = sum(
        abs(float(t.amount)) for t in inflows
        if (t.flow_type or 'income') in COUNTS_AS_BUSINESS_INCOME
    )

    transaction_count = BankTransaction.query.filter(
        BankTransaction.user_id == user_id,
        BankTransaction.date >= start, BankTransaction.date <= end,
    ).count()

    return {
        'income': round(income, 2),
        'expenses': round(expenses, 2),
        'potential_deductions': round(deductible, 2),
        'receipt_count': len(receipts),
        'transaction_count': transaction_count,
    }


def reviewer_seconds(period):
    """Estimated active reviewer time on this close, from the ledger.

    Sum of the gaps between consecutive reviewer actions, each gap capped at
    IDLE_CUTOFF_SECONDS so a lunch break is not billed as work, plus
    SECONDS_PER_ACTION for each action. An estimate, stated as one -- but a
    consistent one, which is what matters for a number tracked over time.
    """
    from models import LedgerEvent
    from utils.ledger import ACTOR_REVIEWER

    exception_ids = [e.id for e in period.exceptions.all()]
    subject_filter = LedgerEvent.subject_id.in_([period.id, *exception_ids])

    times = [
        e.occurred_at for e in LedgerEvent.query.filter(
            subject_filter, LedgerEvent.actor_kind == ACTOR_REVIEWER,
        ).order_by(LedgerEvent.occurred_at.asc()).all()
    ]
    # One reviewer action often writes several field-level events in the same
    # instant. Collapse those, or a single click counts as five actions.
    actions = []
    for t in times:
        if not actions or (t - actions[-1]).total_seconds() > 1:
            actions.append(t)

    if not actions:
        return 0
    gaps = sum(
        min((b - a).total_seconds(), IDLE_CUTOFF_SECONDS)
        for a, b in zip(actions, actions[1:])
    )
    return int(gaps + SECONDS_PER_ACTION * len(actions))


def late_changes(period):
    """Changes to this month's transactions recorded after it was closed."""
    from models import BankTransaction, LedgerEvent, Receipt

    if not period.closed_at:
        return 0
    receipt_ids = [r.id for r in Receipt.query.filter(
        Receipt.user_id == period.user_id,
        Receipt.transaction_date >= period.period_start,
        Receipt.transaction_date <= period.period_end,
    ).all()]
    txn_ids = [t.id for t in BankTransaction.query.filter(
        BankTransaction.user_id == period.user_id,
        BankTransaction.date >= period.period_start,
        BankTransaction.date <= period.period_end,
    ).all()]
    ids = receipt_ids + txn_ids
    if not ids:
        return 0
    return LedgerEvent.query.filter(
        LedgerEvent.subject_id.in_(ids),
        LedgerEvent.occurred_at > period.closed_at,
    ).count()


def summary(period):
    from models import CloseException

    rows = period.exceptions.all()
    open_rows = [e for e in rows if e.status == CloseException.STATUS_OPEN]
    blocking = sum(1 for e in open_rows if e.severity == BLOCKING)
    return {
        **period.to_dict(),
        'blocking_open': blocking,
        'warnings_open': sum(1 for e in open_rows if e.severity == WARNING),
        'resolved': sum(1 for e in rows if e.status == CloseException.STATUS_RESOLVED),
        'waived': sum(1 for e in rows if e.status == CloseException.STATUS_WAIVED),
        'ready_to_close': blocking == 0 and period.period_end < date.today(),
        'totals': period.snapshot or period_totals(
            period.user_id, period.period_start, period.period_end),
        'reviewer_seconds': reviewer_seconds(period),
        'late_changes': late_changes(period),
    }


# --------------------------------------------------------------------------
# The lock
# --------------------------------------------------------------------------

_DATE_FIELD = {'Receipt': 'transaction_date', 'BankTransaction': 'date'}


def enforce_period_locks(session):
    """Refuse changes to transactions that already sat in a closed month.

    Called from the ledger's before_flush hook, so it covers every write path
    -- routes, tasks, scripts -- without any of them having to remember.
    Judged on the row's date *before* the change: that is the month that was
    reviewed. Moving something into a closed month, or adding a new document
    to one, is allowed and shows up as a late change instead, because
    refusing it would throw away a customer's evidence.
    """
    from sqlalchemy import inspect as sa_inspect

    cache = {}

    def locked(user_id, on_date):
        if on_date is None:
            return None
        key = (user_id, on_date)
        if key not in cache:
            with session.no_autoflush:
                cache[key] = closed_period_covering(user_id, on_date, session=session)
        return cache[key]

    candidates = [(i, False) for i in session.dirty] + [(i, True) for i in session.deleted]
    for instance, deleting in candidates:
        field = _DATE_FIELD.get(type(instance).__name__)
        if field is None:
            continue
        state = sa_inspect(instance)
        if not deleting and not state.modified:
            continue
        # Only a change to a tracked column counts. SQLAlchemy can mark a row
        # dirty for a relationship touch that changes nothing on disk.
        if not deleting and not any(
            state.get_history(attr.key, True).has_changes()
            for attr in state.mapper.column_attrs
        ):
            continue

        history = state.get_history(field, True)
        before = history.deleted[0] if history.deleted else getattr(instance, field)
        period = locked(getattr(instance, 'user_id', None), before)
        if period is not None:
            raise PeriodLockedError(
                f'{period.period_start.strftime("%B %Y")} is closed. '
                'Reopen the month to change what was reviewed.'
            )
