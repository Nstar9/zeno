"""Pilot customers: a plan for a fixed time, without billing.

The plan's next step is three real closes, done by hand, measured. Those
customers do not pay yet -- billing waits until the product is ready -- but the
product has to treat them exactly as it would a paying customer, or the closes
prove nothing.

Three rules:

**A pilot is never counted as paying.** Its status is 'pilot', not 'active',
so no revenue or customer count can include one by accident.

**A pilot always ends.** It is granted for a number of days, and entitlement
stops at that moment (utils/plan_limits) without anyone remembering to revoke
it.

**Every grant is on the record** -- who gave it, to whom, until when and why --
and so is every early end, and every pilot that turned into a subscription.
"""

from datetime import datetime, timedelta

from utils.plan_limits import ACTIVE_STATUSES, BOOKS, PILOT_STATUS, TAX

MIN_REASON = 10
MAX_DAYS = 180
PILOT_TIERS = (TAX, BOOKS)


class PilotError(Exception):
    """A pilot change that is not allowed. Message is safe to show the founder."""

    def __init__(self, message, needs_override=False):
        super().__init__(message)
        #: True when the only thing missing is a reason to override eligibility.
        self.needs_override = needs_override


def _reason(raw, what):
    reason = ' '.join(str(raw or '').split())
    if len(reason) < MIN_REASON:
        raise PilotError(f'Say why {what} -- at least a short sentence.')
    return reason


def current_grant(user):
    """The grant that has not been ended, if any."""
    from models import PlanGrant

    return PlanGrant.query.filter_by(user_id=user.id, ended_at=None).order_by(
        PlanGrant.granted_at.desc()
    ).first()


def grant_pilot(user, tier, days, reason, granted_by, now=None, override_reason=None):
    """Put a customer on a plan for `days`, with no billing. Returns the grant."""
    from models import db, PlanGrant

    now = now or datetime.utcnow()
    tier = str(tier or '').strip().lower()
    if tier not in PILOT_TIERS:
        raise PilotError('A pilot is for Zeno Tax or Zeno Books.')
    try:
        days = int(days)
    except (TypeError, ValueError):
        raise PilotError('Give the pilot a length in days.')
    if not 1 <= days <= MAX_DAYS:
        raise PilotError(f'A pilot lasts between 1 and {MAX_DAYS} days.')
    reason = _reason(reason, 'this pilot is being given')

    if user.subscription_status in ACTIVE_STATUSES:
        # Overwriting a real subscription's status would stop billing
        # webhooks from describing the account truthfully.
        raise PilotError('This account already pays. A pilot would overwrite a real subscription.')

    override = None
    if tier == BOOKS:
        # A pilot measures the service on a business it is meant for. Running
        # one on a business it is not for is sometimes worth it -- but only
        # deliberately, and on the record.
        from utils.eligibility import books_fit

        fit = books_fit(user, observe_data=False)
        if not fit['eligible']:
            override = ' '.join(str(override_reason or '').split())
            if len(override) < MIN_REASON:
                raise PilotError(
                    'Not a Zeno Books fit: ' + ' '.join(r['message'] for r in fit['reasons'])
                    + ' Give a reason to go ahead anyway.',
                    needs_override=True,
                )

    previous = current_grant(user)
    if previous is not None:
        previous.ended_at = now
        previous.ended_by = str(granted_by)
        previous.end_reason = 'Replaced by a new pilot grant.'

    grant = PlanGrant(
        user_id=user.id, tier=tier, reason=reason, granted_by=str(granted_by),
        granted_at=now, ends_at=now + timedelta(days=days), eligibility_override=override,
    )
    db.session.add(grant)

    user.subscription_status = PILOT_STATUS
    user.plan_tier = tier
    user.plan_interval = None
    user.pilot_ends_at = grant.ends_at
    db.session.commit()
    return grant


def end_pilot(user, reason, ended_by, now=None):
    """End a pilot before its date. The customer returns to the free plan."""
    from models import db

    now = now or datetime.utcnow()
    if user.subscription_status != PILOT_STATUS:
        raise PilotError('This account is not on a pilot.')
    reason = _reason(reason, 'this pilot is ending')

    grant = current_grant(user)
    if grant is not None:
        grant.ended_at = now
        grant.ended_by = str(ended_by)
        grant.end_reason = reason

    user.subscription_status = 'free'
    user.plan_tier = None
    user.pilot_ends_at = None
    db.session.commit()


def convert_pilot(user, now=None):
    """A pilot started paying. Ends the grant on the record; the caller commits."""
    if user.subscription_status != PILOT_STATUS:
        return None
    grant = current_grant(user)
    if grant is not None:
        grant.ended_at = now or datetime.utcnow()
        grant.ended_by = 'billing'
        grant.end_reason = 'Became a paying customer.'
    user.pilot_ends_at = None
    return grant
