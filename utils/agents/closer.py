"""The closer: runs the month, and escalates only what needs a person.

Every day, for every Zeno Books customer, for each month that has ended and
is not yet closed:

  1. **Tidy.** Match receipts to charges and classify deposits -- the same
     deterministic passes a sync runs, so detection sees current data.
  2. **File what is certain.** An uncategorised receipt from a vendor the
     customer has filed the same way at least three times, without exception,
     is filed that way. Attributed to this agent, with the rule, in the
     ledger. Anything less certain becomes a question instead.
  3. **Detect.** Refresh the month's exceptions.
  4. **Ask.** Keep the customer's request current, suggest answers, chase.
  5. **Hand over.** When nothing is waiting on the customer -- or they have
     been asked three times, or asked Zeno to stop, or cannot be reached --
     send the month to a reviewer with a brief: what was done automatically,
     what the customer said, and a suggested reason wherever the customer's
     own words could justify accepting something.

It never signs off and never waives. It prepares the month so that a person
can do both in minutes.
"""

import uuid
from datetime import date, datetime, timedelta

from flask import current_app

from utils.tasks import task

CLOSE_AGENT_SWEEP = 'close_agent_sweep'
CLOSE_AGENT_RUN = 'close_agent_run'

AGENT_ID = 'close-agent'

#: Bank transactions keep posting for a few days after a month ends. Starting
#: sooner means asking for receipts for charges that have not arrived yet.
START_AFTER_DAYS = 3
#: Months further back than this are not picked up automatically.
LOOKBACK_MONTHS = 3
#: After the last reminder, how long the customer has before handover.
FINAL_GRACE_DAYS = 3
#: Consistent past decisions needed before filing on the customer's behalf.
AUTO_FILE_MIN = 3


# --------------------------------------------------------------------------
# Which months
# --------------------------------------------------------------------------

def _month_start(d, back=0):
    year, month = d.year, d.month - back
    while month < 1:
        month += 12
        year -= 1
    return date(year, month, 1)


def months_to_work(user_id, today):
    """The periods this agent should work today, oldest first."""
    from models import ClosePeriod
    from utils.close import open_period

    last_month_end = _month_start(today) - timedelta(days=1)
    if today >= last_month_end + timedelta(days=START_AFTER_DAYS):
        open_period(user_id, last_month_end.year, last_month_end.month, today=today)

    return ClosePeriod.query.filter(
        ClosePeriod.user_id == user_id,
        ClosePeriod.status != ClosePeriod.STATUS_CLOSED,
        ClosePeriod.period_end < today,
        ClosePeriod.period_start >= _month_start(today, LOOKBACK_MONTHS),
    ).order_by(ClosePeriod.period_start.asc()).all()


# --------------------------------------------------------------------------
# Filing what is certain
# --------------------------------------------------------------------------

def auto_file(period):
    """Categorise receipts exactly as this customer always has. Returns what was filed."""
    from models import db, Receipt
    from utils.agents.questions import customer_categories, display_vendor, vendor_key
    from utils.ledger import ACTOR_AGENT, actor

    receipts = Receipt.query.filter(
        Receipt.user_id == period.user_id,
        Receipt.is_deleted.is_(False),
        Receipt.transaction_date >= period.period_start,
        Receipt.transaction_date <= period.period_end,
        Receipt.processing_status.notin_((Receipt.STATUS_PENDING, Receipt.STATUS_PROCESSING)),
    ).all()
    uncategorised = [r for r in receipts if not (r.category or '').strip()]
    if not uncategorised:
        return []

    history = customer_categories(period.user_id)
    filed = []
    for receipt in uncategorised:
        counter = history.get(vendor_key(receipt.vendor_name))
        # Every past decision agrees, and there are enough of them. One
        # disagreement means the customer files this vendor by context, and
        # context is exactly what the agent does not have.
        if not counter or len(counter) != 1:
            continue
        category, times = next(iter(counter.items()))
        if times < AUTO_FILE_MIN or category == 'Other':
            continue
        with actor(ACTOR_AGENT, actor_id=AGENT_ID,
                   reason=f'Filed like the previous {times} receipts from {display_vendor(receipt.vendor_name)}'[:255],
                   detail={'rule': 'customer_history', 'times': times}):
            receipt.category = category
            db.session.commit()
        filed.append({'receipt_id': str(receipt.id), 'vendor': receipt.vendor_name,
                      'category': category, 'times': times})
    return filed


# --------------------------------------------------------------------------
# Handover
# --------------------------------------------------------------------------

def handover_reason(period, request, today, now):
    """Why this month should go to a reviewer now, or None to keep working it."""
    from models import ClosePeriod, CloseException, CloseRequest, CloseRequestItem
    from utils.agents.chase import MAX_SENDS

    if period.status != ClosePeriod.STATUS_OPEN or period.period_end >= today:
        return None
    # A receipt still being read settles itself within minutes. Handing over
    # now would show the reviewer a problem that is about to disappear.
    if period.exceptions.filter_by(status=CloseException.STATUS_OPEN, kind='still_reading').count():
        return None

    waiting = request.items.filter_by(status=CloseRequestItem.STATUS_OPEN).count() if request else 0
    if not waiting:
        return 'Nothing is waiting on the customer.'
    if request.reminders_stopped_at:
        return f'The customer turned off reminders with {waiting} still unanswered.'
    if request.status == CloseRequest.STATUS_EXPIRED:
        return f'The customer\'s link expired with {waiting} still unanswered.'
    if request.sends == 0 and request.last_send_error:
        return 'Zeno could not reach the customer. They need to be contacted another way.'
    if (request.sends >= MAX_SENDS and request.last_sent_at
            and now >= request.last_sent_at + timedelta(days=FINAL_GRACE_DAYS)):
        return f'Asked {MAX_SENDS} times; {waiting} still unanswered.'
    return None


# --------------------------------------------------------------------------
# The run
# --------------------------------------------------------------------------

def work_period(period, today, now):
    """One month, one pass. Returns the run summary."""
    from utils.agents.asks import sync_request
    from utils.agents.chase import send_request
    from utils.agents.questions import propose_for_request
    from utils.close import refresh_exceptions, submit_for_review
    from utils.ledger import ACTOR_AGENT

    filed = auto_file(period)
    refresh_exceptions(period)
    request = sync_request(period, now)
    suggested = propose_for_request(request) if request else 0
    sent = send_request(request, now) if request else {'sent': False, 'reason': 'nothing to ask'}

    reason = handover_reason(period, request, today, now)
    if reason:
        submit_for_review(period, ACTOR_AGENT, AGENT_ID)

    return {
        'filed': filed,
        'suggested': suggested,
        'message': sent,
        'handed_over': bool(reason),
        'handover_reason': reason,
    }


def run_close_agent(user_id, today=None, trigger='schedule', period_id=None):
    """Work a customer's unclosed months. Returns one run record per month."""
    from models import db, AgentRun, ClosePeriod, User
    from utils.close import CloseError
    from utils.income import classify_user_transactions
    from utils.plan_limits import BOOKS, has_tier
    from utils.transaction_matcher import match_user_transactions

    user = db.session.get(User, user_id)
    if user is None or not has_tier(user, BOOKS):
        return []

    today = today or date.today()
    if period_id is not None:
        period = db.session.get(ClosePeriod, period_id)
        periods = [period] if period is not None and period.user_id == user.id else []
    else:
        periods = months_to_work(user.id, today)
    if not periods:
        return []

    # Once per customer, not per month: both passes cover every open month
    # and step around closed ones.
    match_user_transactions(user.id)
    classify_user_transactions(user.id)
    from utils.invoices import match_deposits

    match_deposits(user.id, today=today)

    results, failed = [], False
    for period in periods:
        now = datetime.utcnow()
        run = AgentRun(user_id=user.id, close_period_id=period.id, agent='closer',
                       trigger=trigger, started_at=now, status=AgentRun.STATUS_OK)
        db.session.add(run)
        db.session.commit()
        run_id = run.id

        try:
            if period.status == ClosePeriod.STATUS_CLOSED:
                summary, status, error = {'skipped': 'This month is closed.'}, AgentRun.STATUS_OK, None
            else:
                summary, status, error = work_period(period, today, now), AgentRun.STATUS_OK, None
        except CloseError as exc:
            db.session.rollback()
            summary, status, error = {}, AgentRun.STATUS_FAILED, str(exc)
            failed = True
        except Exception as exc:
            db.session.rollback()
            current_app.logger.exception(f'close agent failed for period {period.id}')
            summary, status, error = {}, AgentRun.STATUS_FAILED, f'{type(exc).__name__}: {exc}'
            failed = True

        run = db.session.get(AgentRun, run_id)
        run.summary = summary
        run.status = status
        run.error = error[:1000] if error else None
        run.finished_at = datetime.utcnow()
        db.session.commit()
        results.append(run.to_dict())

    if failed and trigger == 'schedule':
        # Let the queue retry. Every step is idempotent -- sends included --
        # so a retry repeats nothing that already happened.
        raise RuntimeError(f'close agent: a month failed for customer {user.id}')
    return results


# --------------------------------------------------------------------------
# What the reviewer sees
# --------------------------------------------------------------------------

def _suggested_note(exception, item):
    """A waiver reason built from the customer's own words, or None."""
    response = (item.response or {}) if item else {}
    if response.get('action') != 'explain' or not response.get('note'):
        return None
    detail = exception.detail or {}
    # The customer's own full stop goes, or the quote ends '."."'.
    note = f'Customer explained: "{response["note"].rstrip(". ")}".'
    if exception.subject_type == 'bank_transaction' and detail.get('amount') is not None:
        note += (f' Bank record shows {detail["amount"]:,.2f} to {detail.get("vendor") or "the payee"}'
                 f' on {detail.get("date")}.')
    return note[:1000]


def brief(period):
    """The month as the agent leaves it for a reviewer."""
    from models import db, AgentRun, CloseException, CloseRequest, CloseRequestItem, LedgerEvent, Receipt
    from utils.agents.asks import public_response
    from utils.agents.chase import next_send_at
    from utils.ledger import ACTOR_AGENT
    from utils.messaging import get_channels

    request = CloseRequest.query.filter_by(close_period_id=period.id).first()
    items = {i.close_exception_id: i for i in request.items.all()} if request else {}

    receipt_ids = [r.id for r in Receipt.query.filter(
        Receipt.user_id == period.user_id,
        Receipt.transaction_date >= period.period_start,
        Receipt.transaction_date <= period.period_end,
    ).with_entities(Receipt.id).all()]
    filed = LedgerEvent.query.filter(
        LedgerEvent.subject_id.in_(receipt_ids),
        LedgerEvent.actor_kind == ACTOR_AGENT,
        LedgerEvent.actor_id == AGENT_ID,
        LedgerEvent.field == 'category',
    ).order_by(LedgerEvent.occurred_at.asc()).all() if receipt_ids else []

    by_exception = {}
    for exception in period.exceptions.all():
        item = items.get(exception.id)
        if item is None:
            continue
        by_exception[str(exception.id)] = {
            'asked': True,
            'item_status': item.status,
            'response': public_response(item.response),
            'responded_at': item.responded_at.isoformat() if item.responded_at else None,
            'proposal': item.proposal,
            'suggested_note': _suggested_note(exception, item)
            if exception.status == CloseException.STATUS_OPEN else None,
        }

    runs = AgentRun.query.filter_by(close_period_id=period.id).order_by(
        AgentRun.started_at.desc()).limit(5).all()
    handover = next((r for r in runs if (r.summary or {}).get('handed_over')), None)

    request_info = None
    if request is not None:
        counts = {s: request.items.filter_by(status=s).count() for s in (
            CloseRequestItem.STATUS_OPEN, CloseRequestItem.STATUS_ANSWERED, CloseRequestItem.STATUS_SETTLED)}
        upcoming = next_send_at(request)
        request_info = {
            'status': request.status,
            'sends': request.sends,
            'first_sent_at': request.first_sent_at.isoformat() if request.first_sent_at else None,
            'last_sent_at': request.last_sent_at.isoformat() if request.last_sent_at else None,
            'next_send_at': upcoming.isoformat() if upcoming else None,
            'last_channels': request.last_channels or [],
            'last_send_error': request.last_send_error,
            'reminders_stopped': request.reminders_stopped_at is not None,
            'counts': counts,
        }

    # Whether this business still fits Zeno Books, for the reviewer to raise
    # with the customer. A flag, never a refusal (utils/eligibility).
    from models import User as _User
    from utils.eligibility import books_fit

    owner = db.session.get(_User, period.user_id)
    fit = books_fit(owner) if owner is not None else None

    return {
        'request': request_info,
        'fit': {'status': fit['status'], 'reasons': fit['reasons'], 'flags': fit['flags']} if fit else None,
        'filed': [{'receipt_id': str(e.subject_id), 'category': e.new_value, 'reason': e.reason,
                   'at': e.occurred_at.isoformat()} for e in filed],
        'by_exception': by_exception,
        'handover_reason': (handover.summary or {}).get('handover_reason') if handover else None,
        'runs': [r.to_dict() for r in runs],
        'channels_configured': [c.name for c in get_channels() if c.configured()],
    }


def customer_status(period):
    """What the customer's Books screen says about the agent. No reviewer detail."""
    from models import CloseRequest
    from utils.agents.chase import next_send_at

    request = CloseRequest.query.filter_by(close_period_id=period.id).first()
    if request is None:
        return None
    upcoming = next_send_at(request)
    return {
        'status': request.status,
        'sends': request.sends,
        'last_sent_at': request.last_sent_at.isoformat() if request.last_sent_at else None,
        'next_send_at': upcoming.isoformat() if upcoming else None,
        'reminders_stopped': request.reminders_stopped_at is not None,
    }


# --------------------------------------------------------------------------
# Scheduling
# --------------------------------------------------------------------------

@task(CLOSE_AGENT_SWEEP)
def sweep_close_agents(payload=None):
    """Daily: queue one run per Zeno Books customer.

    The sweep only decides who. Each customer runs in their own task so one
    slow or failing account cannot hold up everyone else's month.
    """
    from models import User
    from utils.plan_limits import BOOKS, has_tier
    from utils.tasks import enqueue

    today = (payload or {}).get('today')
    today = date.fromisoformat(today) if today else date.today()

    queued = 0
    for user in User.query.filter(User.plan_tier == BOOKS).all():
        if not has_tier(user, BOOKS):
            continue
        enqueue(CLOSE_AGENT_RUN, {'user_id': str(user.id), 'today': today.isoformat()})
        queued += 1

    current_app.logger.info(f'close agent sweep {today}: queued {queued}')
    return queued


@task(CLOSE_AGENT_RUN)
def run_for_customer(payload):
    try:
        user_id = uuid.UUID(str(payload['user_id']))
        today = date.fromisoformat(payload['today']) if payload.get('today') else None
    except (KeyError, ValueError, TypeError):
        current_app.logger.error(f'malformed close agent payload: {payload!r}')
        return []
    return run_close_agent(user_id, today=today, trigger='schedule')
