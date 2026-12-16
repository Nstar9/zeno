"""Minutes per close: the number the company runs on.

Everything in the plan -- the agents, the eval corpus, model routing, India at
Indian prices -- is justified only if the cost of closing a month keeps
falling. So this module answers, for every signed-off month:

  * how many reviewer minutes it took (measured from the ledger, see
    utils/close.reviewer_seconds -- never from a timer someone starts);
  * how long after the month ended it was signed off;
  * how each problem stopped standing in the way, which is where the
    minutes actually go:

        customer_answered     fixed by the customer answering Zeno's request
        agent                 fixed by a close agent's rule
        fixed_in_zeno         the data was fixed anywhere else in Zeno
        accepted_by_reviewer  waived by a reviewer, with a reason
        warning_left_open     a warning the reviewer closed the month over

The share handled without a reviewer is the one to watch. Reviewer minutes
fall when that share rises, and not otherwise.

Test and dev accounts are left out by default, so a founder rehearsing a close
does not become the company's baseline.
"""

import math
from collections import Counter, defaultdict
from datetime import datetime
from statistics import median

ENDED_BY_CUSTOMER = 'customer_answered'
ENDED_BY_AGENT = 'agent'
ENDED_IN_ZENO = 'fixed_in_zeno'
ENDED_BY_REVIEWER = 'accepted_by_reviewer'
LEFT_AS_WARNING = 'warning_left_open'

ENDINGS = (ENDED_BY_CUSTOMER, ENDED_BY_AGENT, ENDED_IN_ZENO, ENDED_BY_REVIEWER, LEFT_AS_WARNING)

#: Answers that change the data. An explanation does not fix anything by
#: itself; if the problem ended after one, a reviewer accepted it.
DATA_ANSWERS = frozenset({'category', 'flow', 'confirm', 'fields', 'receipt'})

ENDING_LABELS = {
    ENDED_BY_CUSTOMER: "fixed by the customer's answers",
    ENDED_BY_AGENT: 'fixed by the agent',
    ENDED_IN_ZENO: 'fixed elsewhere in Zeno',
    ENDED_BY_REVIEWER: 'accepted by the reviewer',
    LEFT_AS_WARNING: 'warnings left open',
}


def percentile(values, pct):
    """Nearest-rank percentile: always a value that actually occurred."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return ordered[rank - 1]


def close_row(period, customer_email=None):
    """One signed-off month, measured."""
    from models import db, CloseException, CloseRequest, LedgerEvent, Receipt
    from utils.close import reviewer_seconds
    from utils.ledger import ACTOR_AGENT

    closed_at = period.closed_at or datetime.utcnow()
    exceptions = period.exceptions.all()
    request = CloseRequest.query.filter_by(close_period_id=period.id).first()
    items = {i.close_exception_id: i for i in request.items.all()} if request else {}

    subject_ids = {e.subject_id for e in exceptions}
    agent_touched = {
        subject_id for (subject_id,) in db.session.query(LedgerEvent.subject_id).filter(
            LedgerEvent.subject_id.in_(subject_ids),
            LedgerEvent.actor_kind == ACTOR_AGENT,
            LedgerEvent.field.isnot(None),
            LedgerEvent.occurred_at <= closed_at,
        ).distinct()
    } if subject_ids else set()

    ended = Counter({ending: 0 for ending in ENDINGS})
    for exception in exceptions:
        if exception.status == CloseException.STATUS_WAIVED:
            ended[ENDED_BY_REVIEWER] += 1
        elif exception.status == CloseException.STATUS_RESOLVED:
            item = items.get(exception.id)
            answer = (item.response or {}) if item else {}
            if answer.get('action') in DATA_ANSWERS:
                ended[ENDED_BY_CUSTOMER] += 1
            elif exception.subject_id in agent_touched:
                ended[ENDED_BY_AGENT] += 1
            else:
                ended[ENDED_IN_ZENO] += 1
        else:
            ended[LEFT_AS_WARNING] += 1

    receipt_ids = [rid for (rid,) in db.session.query(Receipt.id).filter(
        Receipt.user_id == period.user_id,
        Receipt.transaction_date >= period.period_start,
        Receipt.transaction_date <= period.period_end,
    ).all()]
    filed_by_agent = LedgerEvent.query.filter(
        LedgerEvent.subject_id.in_(receipt_ids),
        LedgerEvent.actor_kind == ACTOR_AGENT,
        LedgerEvent.field == 'category',
        LedgerEvent.occurred_at <= closed_at,
    ).count() if receipt_ids else 0

    return {
        'period_id': str(period.id),
        'customer_email': customer_email,
        'month': period.period_start.isoformat(),
        'closed_at': closed_at.isoformat() + 'Z',
        'reviewer_minutes': round(reviewer_seconds(period) / 60, 1),
        'days_to_close': (closed_at.date() - period.period_end).days,
        'reopened': period.reopened_count or 0,
        'exceptions': len(exceptions),
        'ended': dict(ended),
        'filed_by_agent': filed_by_agent,
        'messages_sent': request.sends if request else 0,
        'asked': len(items),
        'answered': sum(1 for i in items.values() if i.response),
    }


def summarize(rows):
    minutes = [r['reviewer_minutes'] for r in rows]
    days = [r['days_to_close'] for r in rows]
    ended = Counter({ending: 0 for ending in ENDINGS})
    for r in rows:
        ended.update(r['ended'])

    settled = sum(ended[e] for e in (ENDED_BY_CUSTOMER, ENDED_BY_AGENT, ENDED_IN_ZENO, ENDED_BY_REVIEWER))
    without_reviewer = ended[ENDED_BY_CUSTOMER] + ended[ENDED_BY_AGENT] + ended[ENDED_IN_ZENO]
    asked = sum(r['asked'] for r in rows)
    answered = sum(r['answered'] for r in rows)

    return {
        'closes': len(rows),
        'median_reviewer_minutes': round(median(minutes), 1) if rows else None,
        'p90_reviewer_minutes': percentile(minutes, 90),
        'total_reviewer_minutes': round(sum(minutes), 1),
        'median_days_to_close': median(days) if rows else None,
        'exceptions': sum(r['exceptions'] for r in rows),
        'ended': dict(ended),
        'handled_without_reviewer': round(without_reviewer / settled, 3) if settled else None,
        'filed_by_agent': sum(r['filed_by_agent'] for r in rows),
        'customer_answer_rate': round(answered / asked, 3) if asked else None,
        'reopened': sum(1 for r in rows if r['reopened']),
    }


def by_month(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r['closed_at'][:7]].append(r['reviewer_minutes'])
    return [
        {'month': month, 'closes': len(values), 'median_reviewer_minutes': round(median(values), 1)}
        for month, values in sorted(groups.items())
    ]


def close_metrics(since=None, include_test=False):
    """Every signed-off month since `since`, measured and summarised."""
    from models import ClosePeriod, User
    from utils.user_classification import signup_kind

    query = ClosePeriod.query.filter(ClosePeriod.status == ClosePeriod.STATUS_CLOSED)
    if since is not None:
        query = query.filter(ClosePeriod.closed_at >= since)
    periods = query.order_by(ClosePeriod.closed_at.desc()).all()

    owners = {
        u.id: u for u in User.query.filter(User.id.in_({p.user_id for p in periods})).all()
    } if periods else {}

    rows = []
    for period in periods:
        email = getattr(owners.get(period.user_id), 'email', None)
        if not include_test and signup_kind(email) == 'test':
            continue
        rows.append(close_row(period, email))

    return {
        'generated_at': datetime.utcnow().isoformat() + 'Z',
        'since': since.isoformat() + 'Z' if since else None,
        'include_test': include_test,
        'summary': summarize(rows),
        'by_month': by_month(rows),
        'closes': rows,
    }


def format_close_report(metrics):
    """The monthly internal report, as plain text."""
    s = metrics['summary']
    if not s['closes']:
        return 'No months have been signed off in this window.'

    def pct(value):
        return '—' if value is None else f'{round(value * 100)}%'

    lines = [
        f"Closes signed off: {s['closes']}",
        f"Minutes per close:  median {s['median_reviewer_minutes']}   "
        f"p90 {s['p90_reviewer_minutes']}   total {s['total_reviewer_minutes']}",
        f"Days to close:      median {s['median_days_to_close']}",
        f"Problems found:     {s['exceptions']}",
    ]
    width = max(len(label) for label in ENDING_LABELS.values())
    for ending in ENDINGS:
        lines.append(f"  {ENDING_LABELS[ending]:<{width}}  {s['ended'][ending]}")
    lines += [
        f"Handled without the reviewer: {pct(s['handled_without_reviewer'])}",
        f"Receipts filed by the agent: {s['filed_by_agent']}",
        f"Customer answer rate: {pct(s['customer_answer_rate'])}",
        f"Reopened: {s['reopened']}",
        '',
        'By month:',
    ]
    for month in metrics['by_month']:
        closes = f"{month['closes']} close{'' if month['closes'] == 1 else 's'}"
        lines.append(f"  {month['month']}  {closes}  median {month['median_reviewer_minutes']} min")
    return '\n'.join(lines)
