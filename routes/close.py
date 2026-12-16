"""The monthly close, over HTTP.

Two audiences, deliberately kept apart:

  customers  see their own months and the problems in them, and fix the
             underlying data through the normal receipt and bank endpoints;
  reviewers  work a queue across customers, waive with reasons, sign off,
             and reopen.

A customer can never sign off their own books -- that is the whole value of a
reviewed close. And a period that belongs to someone else is reported as not
found rather than forbidden, so the API never confirms another customer's
month exists.

Reviewers are founders, who see every customer, and people granted the
reviewer role, who see only the customers assigned to them (utils/staff).
Nobody -- founder or not -- reviews their own books.
"""

import uuid

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from utils.team import current_business_id
from sqlalchemy import false

from models import db, ClosePeriod, CloseException, CloseRequest, CloseRequestItem, User
from utils.staff import can_review, is_reviewer, reviewable_customer_ids
from utils.close import (
    blocking_open,
    open_period,
    refresh_exceptions,
    reopen,
    sign_off,
    submit_for_review,
    summary,
    waive_exception,
)
from utils.agents.asks import answer_item
from utils.agents.closer import brief, customer_status, run_close_agent
from utils.ledger import ACTOR_CUSTOMER, ACTOR_REVIEWER
from utils.plan_limits import BOOKS, has_tier

close_bp = Blueprint('close', __name__)


def _uuid(value):
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        return None


def _caller():
    user_id = _uuid(current_business_id())
    return db.session.get(User, user_id) if user_id else None


def _unauthorized():
    return jsonify({'error': 'Unauthorized'}), 401


def _reviewers_only():
    return jsonify({
        'error': 'Reviewer only',
        'message': 'Only a Zeno reviewer can do this. A business cannot sign off its own books.',
        'code': 'REVIEWER_ONLY',
    }), 403


def _not_found():
    return jsonify({'error': 'Not found'}), 404


def _books_or_403(user):
    if is_reviewer(user) or has_tier(user, BOOKS):
        return None
    return jsonify({
        'error': 'Zeno Books feature',
        'message': 'The monthly close is part of Zeno Books.',
        'code': 'PLAN_REQUIRED',
        'required_tier': BOOKS,
        'upgrade_url': '/pricing',
    }), 403


def _target_user_id(user, payload=None):
    """Whose books: a reviewer may act for a customer, a customer only for themself."""
    requested = (payload or {}).get('user_id') or request.args.get('user_id')
    if not requested:
        return user.id
    target = _uuid(requested)
    if target == user.id:
        return user.id
    # Another business's months, only for someone allowed to review them.
    return target if target is not None and can_review(user, target) else None


def _period(user, period_id):
    pid = _uuid(period_id)
    period = db.session.get(ClosePeriod, pid) if pid else None
    if period is None or (period.user_id != user.id and not can_review(user, period.user_id)):
        return None
    return period


def _detail(period, viewer):
    rows = period.exceptions.order_by(
        CloseException.severity.asc(),      # 'blocking' sorts before 'warning'
        CloseException.detected_at.asc(),
    ).all()
    # A reviewer gets the agent's full brief; a customer only learns whether
    # Zeno is asking them for anything, and when it will ask again.
    agent = brief(period) if can_review(viewer, period.user_id) else customer_status(period)
    return {**summary(period), 'exceptions': [e.to_dict() for e in rows], 'agent': agent}


@close_bp.route('/periods', methods=['POST'])
@jwt_required()
def create_period():
    user = _caller()
    if not user:
        return _unauthorized()
    denied = _books_or_403(user)
    if denied:
        return denied

    payload = request.get_json(silent=True) or {}
    try:
        year, month = int(payload.get('year')), int(payload.get('month'))
    except (TypeError, ValueError):
        return jsonify({'error': 'year and month are required'}), 400

    target = _target_user_id(user, payload)
    if target is None or db.session.get(User, target) is None:
        return _not_found()

    return jsonify(_detail(open_period(target, year, month), user)), 200


@close_bp.route('/periods', methods=['GET'])
@jwt_required()
def list_periods():
    user = _caller()
    if not user:
        return _unauthorized()
    denied = _books_or_403(user)
    if denied:
        return denied

    target = _target_user_id(user)
    if target is None:
        return _not_found()
    periods = ClosePeriod.query.filter_by(user_id=target).order_by(
        ClosePeriod.period_start.desc()
    ).all()
    return jsonify({
        'periods': [{**p.to_dict(), 'blocking_open': blocking_open(p)} for p in periods],
    }), 200


@close_bp.route('/periods/<period_id>', methods=['GET'])
@jwt_required()
def get_period(period_id):
    user = _caller()
    if not user:
        return _unauthorized()
    period = _period(user, period_id)
    if period is None:
        return _not_found()
    return jsonify(_detail(period, user)), 200


@close_bp.route('/periods/<period_id>/refresh', methods=['POST'])
@jwt_required()
def refresh_period(period_id):
    user = _caller()
    if not user:
        return _unauthorized()
    period = _period(user, period_id)
    if period is None:
        return _not_found()
    refresh_exceptions(period)
    return jsonify(_detail(period, user)), 200


@close_bp.route('/periods/<period_id>/submit', methods=['POST'])
@jwt_required()
def submit_period(period_id):
    user = _caller()
    if not user:
        return _unauthorized()
    period = _period(user, period_id)
    if period is None:
        return _not_found()

    kind = ACTOR_REVIEWER if can_review(user, period.user_id) else ACTOR_CUSTOMER
    submit_for_review(period, kind, user.id)
    return jsonify(_detail(period, user)), 200


@close_bp.route('/periods/<period_id>/sign-off', methods=['POST'])
@jwt_required()
def sign_off_period(period_id):
    user = _caller()
    if not user:
        return _unauthorized()
    period = _period(user, period_id)
    if period is None:
        return _not_found()
    if not can_review(user, period.user_id):
        return _reviewers_only()

    sign_off(period, user.id)
    return jsonify(_detail(period, user)), 200


@close_bp.route('/periods/<period_id>/reopen', methods=['POST'])
@jwt_required()
def reopen_period(period_id):
    user = _caller()
    if not user:
        return _unauthorized()
    period = _period(user, period_id)
    if period is None:
        return _not_found()
    if not can_review(user, period.user_id):
        return _reviewers_only()

    reopen(period, user.id, (request.get_json(silent=True) or {}).get('reason'))
    return jsonify(_detail(period, user)), 200


@close_bp.route('/exceptions/<exception_id>/waive', methods=['POST'])
@jwt_required()
def waive(exception_id):
    user = _caller()
    if not user:
        return _unauthorized()
    eid = _uuid(exception_id)
    exception = db.session.get(CloseException, eid) if eid else None
    if exception is None or (exception.user_id != user.id and not can_review(user, exception.user_id)):
        return _not_found()
    if not can_review(user, exception.user_id):
        return _reviewers_only()

    waive_exception(exception, user.id, (request.get_json(silent=True) or {}).get('note'))
    return jsonify({'exception': exception.to_dict(), 'period': summary(exception.period)}), 200


@close_bp.route('/review-queue', methods=['GET'])
@jwt_required()
def review_queue():
    """Months waiting on a reviewer, oldest submission first."""
    user = _caller()
    if not user:
        return _unauthorized()
    if not is_reviewer(user):
        return _reviewers_only()

    query = ClosePeriod.query.filter_by(status=ClosePeriod.STATUS_IN_REVIEW)
    scope = reviewable_customer_ids(user)
    if scope is not None:
        # A reviewer's queue is their customers' months and nobody else's.
        query = query.filter(ClosePeriod.user_id.in_(scope)) if scope else query.filter(false())
    periods = [
        p for p in query.order_by(ClosePeriod.submitted_at.asc()).all()
        if p.user_id != user.id    # never your own books, founders included
    ]
    owners = {u.id: u for u in User.query.filter(
        User.id.in_([p.user_id for p in periods])
    ).all()} if periods else {}

    return jsonify({
        'queue': [
            {
                **p.to_dict(),
                'customer_email': getattr(owners.get(p.user_id), 'email', None),
                'blocking_open': blocking_open(p),
            }
            for p in periods
        ],
    }), 200


# --------------------------------------------------------------------------
# The agents
# --------------------------------------------------------------------------

@close_bp.route('/periods/<period_id>/request', methods=['GET'])
@jwt_required()
def period_request(period_id):
    """What Zeno is asking the customer for this month, for the signed-in app."""
    from routes.close_requests import current_view

    user = _caller()
    if not user:
        return _unauthorized()
    period = _period(user, period_id)
    if period is None:
        return _not_found()
    close_request = CloseRequest.query.filter_by(close_period_id=period.id).first()
    return jsonify({'request': current_view(close_request) if close_request else None}), 200


def _own_item(user, item_id):
    item_uuid = _uuid(item_id)
    item = db.session.get(CloseRequestItem, item_uuid) if item_uuid else None
    # Only the business itself answers its questions. A reviewer acting on
    # the customer's word would erase the difference between the two.
    if item is None or item.user_id != user.id:
        return None
    return item


@close_bp.route('/request-items/<item_id>/answer', methods=['POST'])
@jwt_required()
def answer_request_item(item_id):
    from routes.close_requests import current_view

    user = _caller()
    if not user:
        return _unauthorized()
    denied = _books_or_403(user)
    if denied:
        return denied
    item = _own_item(user, item_id)
    if item is None:
        return _not_found()
    answer_item(item, request.get_json(silent=True) or {}, user.id)
    return jsonify({'request': current_view(item.request)}), 200


@close_bp.route('/request-items/<item_id>/evidence', methods=['POST'])
@jwt_required()
def request_item_evidence(item_id):
    from routes.close_requests import current_view, receive_evidence

    user = _caller()
    if not user:
        return _unauthorized()
    denied = _books_or_403(user)
    if denied:
        return denied
    item = _own_item(user, item_id)
    if item is None:
        return _not_found()
    refused = receive_evidence(item, user)
    if refused:
        return refused
    return jsonify({'request': current_view(item.request)}), 201


@close_bp.route('/periods/<period_id>/run-agent', methods=['POST'])
@jwt_required()
def run_agent(period_id):
    """Run the close agent on one month now, instead of waiting for tomorrow."""
    user = _caller()
    if not user:
        return _unauthorized()
    period = _period(user, period_id)
    if period is None:
        return _not_found()
    if not can_review(user, period.user_id):
        return _reviewers_only()

    runs = run_close_agent(period.user_id, trigger='reviewer', period_id=period.id)
    if not runs:
        return jsonify({
            'error': 'Agent did not run',
            'message': 'The close agent works for Zeno Books customers only.',
            'code': 'AGENT_NOT_ELIGIBLE',
        }), 400
    db.session.refresh(period)
    return jsonify({**_detail(period, user), 'runs': runs}), 200
