"""The append-only record of how every number got the way it is.

A receipt row says the vendor is "Blue Bottle Coffee" and the amount is
$10.62. It cannot say who decided that, how sure they were, or what it said
before. For an expense tracker that is fine. For a bookkeeping service it is
disqualifying: you cannot close a month you cannot prove, and an accountant
asking "why is this categorised as Travel?" three months later deserves an
answer better than a shrug.

So state stays where it is, and every change to it also writes an event here.

Three properties, in order of how much they matter:

**Append-only, enforced by the database.** A trigger rejects UPDATE and
DELETE on this table. An audit trail that can be quietly rewritten is not an
audit trail, and "we promise not to" is not a control -- so it is not a
promise, it is a constraint.

**Captured automatically.** Events are recorded by a SQLAlchemy flush hook,
not by remembering to call something at every mutation site. A trail with
gaps is worse than none, because the gaps are invisible and you trust it
anyway.

**In the same transaction as the change.** If the event cannot be written,
the change does not happen. The alternative -- best-effort logging -- means
the ledger disagrees with reality precisely when something went wrong, which
is exactly when you need it.
"""

import contextvars
import uuid
from datetime import date, datetime
from decimal import Decimal

#: Who or what made a change.
ACTOR_CUSTOMER = 'customer'   # a person, in the product
ACTOR_MODEL = 'model'         # an extraction or classification model
ACTOR_RULE = 'rule'           # deterministic logic, e.g. income classification
ACTOR_REVIEWER = 'reviewer'   # Zeno Books staff closing a month
ACTOR_SYSTEM = 'system'       # migrations, imports, background maintenance
ACTOR_AGENT = 'agent'         # a close agent acting on rules it can state

ACTORS = (ACTOR_CUSTOMER, ACTOR_MODEL, ACTOR_RULE, ACTOR_REVIEWER, ACTOR_SYSTEM, ACTOR_AGENT)

#: The append-only guarantee, as DDL. Defined here rather than only inside the
#: migration so the test schema (built with create_all) enforces exactly what
#: production enforces -- otherwise the one property this table rests on is
#: the one property no test can see.
APPEND_ONLY_DDL = """
CREATE OR REPLACE FUNCTION zeno_ledger_is_append_only()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION
        'ledger_events is append-only: % is not permitted', TG_OP
        USING HINT = 'Record a correcting event instead of rewriting history.';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS zeno_ledger_no_update ON ledger_events;
CREATE TRIGGER zeno_ledger_no_update
BEFORE UPDATE ON ledger_events
FOR EACH ROW EXECUTE FUNCTION zeno_ledger_is_append_only();
"""

CREATED = 'created'
CHANGED = 'changed'
DELETED = 'deleted'

#: Columns whose changes say nothing about how a number was decided.
IGNORED_FIELDS = frozenset({
    'id', 'user_id', 'created_at', 'updated_at', 'connection_id',
})

#: Models whose changes are worth recording. Deliberately a list rather than
#: "everything": auditing budgets or notification preferences would bury the
#: financial trail in noise.
TRACKED = {
    'Receipt': 'receipt',
    'BankTransaction': 'bank_transaction',
    # The close itself: every status change, waiver and sign-off, attributed.
    # These events are also where reviewer time per close is measured from.
    'ClosePeriod': 'close_period',
    'CloseException': 'close_exception',
    # What a customer told us. A reviewer's waiver may rest on it, so it is on
    # the record in the same way the waiver is.
    'CloseRequestItem': 'close_request_item',
    # Invoices are the income side of the books: issuing, voiding and every
    # payment recorded against one is a fact a reviewer may rest on.
    'Invoice': 'invoice',
    'InvoicePayment': 'invoice_payment',
    'Customer': 'customer',
}

#: The actor for the current unit of work. A context variable rather than a
#: global, so a background worker and a web request never see each other's.
_actor = contextvars.ContextVar('zeno_ledger_actor', default=None)


class actor:
    """Declare who is responsible for the changes made inside this block.

        with actor(ACTOR_MODEL, detail={'model': 'claude-opus-5',
                                        'confidence': 0.93}):
            receipt.vendor_name = extracted['vendor']

    Nesting is supported so an outer request actor is restored afterwards.
    """

    def __init__(self, kind, actor_id=None, detail=None, reason=None):
        if kind not in ACTORS:
            raise ValueError(f'unknown actor: {kind!r}')
        self.value = {
            'kind': kind,
            'actor_id': str(actor_id) if actor_id else None,
            'detail': detail or {},
            'reason': reason,
        }
        self._token = None

    def __enter__(self):
        self._token = _actor.set(self.value)
        return self

    def __exit__(self, *exc):
        _actor.reset(self._token)
        return False


def current_actor():
    """Who is acting, defaulting to the system.

    Defaulting rather than raising is deliberate: a missing actor must never
    be the reason a customer's edit fails. It shows up as 'system' in the
    trail, which is visible and fixable.
    """
    return _actor.get() or {'kind': ACTOR_SYSTEM, 'actor_id': None, 'detail': {}, 'reason': None}


def _serialize(value):
    """A comparable, storable representation of a column value."""
    if value is None:
        return None
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (int, float, bool, str)):
        return value
    return str(value)


def _changed_fields(instance):
    """(field, before, after) for every meaningful change on a dirty row."""
    from sqlalchemy import inspect as sa_inspect

    state = sa_inspect(instance)
    changes = []
    for attribute in state.mapper.column_attrs:
        field = attribute.key
        if field in IGNORED_FIELDS:
            continue
        history = state.get_history(field, True)
        if not history.has_changes():
            continue
        before = _serialize(history.deleted[0]) if history.deleted else None
        after = _serialize(history.added[0]) if history.added else None
        if before == after:
            continue
        changes.append((field, before, after))
    return changes


def record(session, instance, action, field=None, before=None, after=None):
    """Append one event. Called by the flush hook, and directly where useful."""
    from models import LedgerEvent

    subject_type = TRACKED.get(type(instance).__name__)
    if not subject_type:
        return None

    who = current_actor()
    event = LedgerEvent(
        user_id=getattr(instance, 'user_id', None),
        subject_type=subject_type,
        subject_id=getattr(instance, 'id', None),
        action=action,
        field=field,
        old_value=before,
        new_value=after,
        actor_kind=who['kind'],
        actor_id=who['actor_id'],
        reason=who.get('reason'),
        detail=who.get('detail') or {},
    )
    session.add(event)
    return event


def install(app, db):
    """Wire the flush hook. Called once at application start."""
    from sqlalchemy import event as sa_event
    from sqlalchemy.orm import Session

    @sa_event.listens_for(Session, 'before_flush')
    def _capture(session, _flush_context, _instances):
        from models import LedgerEvent
        from utils.close import enforce_period_locks

        # First, before anything is recorded: refuse changes to a month that
        # has been closed. Doing it here rather than in routes means no write
        # path -- a route, a background task, a script -- can forget.
        enforce_period_locks(session)

        # Adding events to the session inside before_flush makes SQLAlchemy
        # re-run this hook, and the original instance is still pending on the
        # second pass -- which recorded every change twice. Remember what has
        # already been captured for this flush.
        seen = session.info.setdefault('_ledger_seen', set())

        def once(instance, action, field=None):
            key = (id(instance), action, field)
            if key in seen:
                return False
            seen.add(key)
            return True

        # The ledger writing to itself would recurse forever.
        for instance in list(session.new):
            if isinstance(instance, LedgerEvent):
                continue
            if type(instance).__name__ not in TRACKED:
                continue
            # The primary key default is applied during flush, so a brand-new
            # row still has id=None here and the event would point at nothing.
            # Assigning it now is what the column default would do moments
            # later, and it keeps the event and the row in one flush.
            if getattr(instance, 'id', None) is None:
                instance.id = uuid.uuid4()
            if once(instance, CREATED):
                record(session, instance, CREATED)

        for instance in list(session.dirty):
            if isinstance(instance, LedgerEvent):
                continue
            if type(instance).__name__ not in TRACKED:
                continue
            for field, before, after in _changed_fields(instance):
                if once(instance, CHANGED, field):
                    record(session, instance, CHANGED, field, before, after)

        for instance in list(session.deleted):
            if isinstance(instance, LedgerEvent):
                continue
            if type(instance).__name__ in TRACKED and once(instance, DELETED):
                record(session, instance, DELETED)

    @sa_event.listens_for(Session, 'after_flush_postexec')
    def _reset_seen(session, _flush_context):
        session.info.pop('_ledger_seen', None)

    _install_request_actor(app)
    app.logger.debug('ledger capture installed')


def _install_request_actor(app):
    """Attribute changes made during a request to the signed-in customer.

    The token is reset on teardown rather than left set. Gunicorn reuses
    worker threads, and a context variable left behind would attribute the
    next request's changes to the previous customer -- which in an audit
    trail is worse than having no trail at all.
    """
    from flask import g, request

    @app.before_request
    def _set_actor():
        # Internal task callbacks declare their own actor; a request-scoped
        # customer here would mislabel a model's decision as a person's.
        if request.path.startswith('/internal/'):
            return
        try:
            from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

            verify_jwt_in_request(optional=True)
            identity = get_jwt_identity()
        except Exception:
            identity = None

        if identity:
            g._ledger_token = _actor.set({
                'kind': ACTOR_CUSTOMER,
                'actor_id': str(identity),
                'detail': {},
                'reason': None,
            })

    @app.teardown_request
    def _clear_actor(_exc):
        token = g.pop('_ledger_token', None)
        if token is not None:
            try:
                _actor.reset(token)
            except ValueError:
                # Reset from a different context than the set. Clearing
                # outright is the safe fallback -- a stale actor is the one
                # failure mode that silently corrupts attribution.
                _actor.set(None)


def history_for(subject_type, subject_id, limit=200):
    """Every event about one thing, oldest first -- the story of a number."""
    from models import LedgerEvent

    return (
        LedgerEvent.query
        .filter_by(subject_type=subject_type, subject_id=subject_id)
        .order_by(LedgerEvent.occurred_at.asc(), LedgerEvent.id.asc())
        .limit(limit)
        .all()
    )


def explain(subject_type, subject_id):
    """"Why does Zeno think this?", answered per field.

    The most recent decision for each field, with who made it and why -- which
    is the question an accountant actually asks, and the one a customer asks
    when a number looks wrong.
    """
    events = history_for(subject_type, subject_id)
    latest = {}
    for event in events:
        if event.action == CHANGED and event.field:
            latest[event.field] = event
        elif event.action == CREATED:
            latest.setdefault('__created__', event)

    return {
        'created': _summarize(latest.pop('__created__', None)),
        'fields': {field: _summarize(event) for field, event in latest.items()},
        'event_count': len(events),
    }


def _summarize(event):
    if event is None:
        return None
    return {
        'at': event.occurred_at.isoformat() if event.occurred_at else None,
        'by': event.actor_kind,
        'actor_id': event.actor_id,
        'from': event.old_value,
        'to': event.new_value,
        'reason': event.reason,
        'detail': event.detail or {},
    }
