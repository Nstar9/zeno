"""Founder admin: see signups, Pro users, and recent activity."""

import uuid
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy import func, or_

from models import db, User, Receipt, EarlyAccessLead
from utils.admin_access import is_admin
from utils.pilots import PilotError, end_pilot, grant_pilot
from utils.staff import (
    StaffError, assign_customer, grant_reviewer, revoke_reviewer, staff_directory, unassign_customer,
)
from utils.plan_limits import BOOKS, PILOT_STATUS, get_plan_summary, ai_scans_used
from utils.user_classification import signup_kind

admin_bp = Blueprint('admin', __name__)


def _current_user():
    user_id = get_jwt_identity()
    if not user_id:
        return None
    try:
        return db.session.get(User, uuid.UUID(str(user_id)))
    except (ValueError, TypeError):
        return None


def _forbidden():
    return jsonify({
        'error': 'Forbidden',
        'message': 'Founder admin access only.',
    }), 403


def _count_by_kind():
    counts = {'customer': 0, 'founder': 0, 'test': 0}
    for (email,) in db.session.query(User.email).all():
        counts[signup_kind(email)] += 1
    return counts


@admin_bp.route('/overview', methods=['GET', 'OPTIONS'])
@jwt_required()
def admin_overview():
    if request.method == 'OPTIONS':
        return '', 200

    user = _current_user()
    if not is_admin(user):
        return _forbidden()

    now = datetime.utcnow()
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)

    kind_counts = _count_by_kind()
    total_users = sum(kind_counts.values())
    pro_users = User.query.filter_by(subscription_status='active').count()

    new_this_week = User.query.filter(User.created_at >= week_ago).count()
    new_this_month = User.query.filter(User.created_at >= month_ago).count()

    active_receipt_users = db.session.query(Receipt.user_id).filter(
        Receipt.is_deleted.is_(False),
        Receipt.created_at >= month_ago,
    ).distinct()

    active_last_30_days = User.query.filter(
        or_(
            User.id.in_(active_receipt_users),
            User.updated_at >= month_ago,
        )
    ).count()

    waitlist = EarlyAccessLead.query.count()
    # Counted apart from paying customers, always.
    pilots = User.query.filter(
        User.subscription_status == PILOT_STATUS,
        User.pilot_ends_at > now,
    ).count()

    return jsonify({
        'generated_at': now.isoformat() + 'Z',
        'totals': {
            'users': total_users,
            'real_customers': kind_counts['customer'],
            'founder_accounts': kind_counts['founder'],
            'test_accounts': kind_counts['test'],
            'pro': pro_users,
            'pilots': pilots,
            'free': total_users - pro_users,
            'active_last_30_days': active_last_30_days,
            'new_this_week': new_this_week,
            'new_this_month': new_this_month,
            'area44_waitlist': waitlist,
        },
        'notes': {
            'active_definition': 'Uploaded a receipt or had account activity in the last 30 days.',
            'real_customers': 'Signups that are not your founder emails or obvious test/dev accounts.',
            'google_analytics': 'GA shows page traffic only — not user names or emails.',
            'stripe': 'Paying subscribers appear in Stripe Dashboard → Customers.',
        },
    }), 200


@admin_bp.route('/users', methods=['GET', 'OPTIONS'])
@jwt_required()
def admin_users():
    if request.method == 'OPTIONS':
        return '', 200

    user = _current_user()
    if not is_admin(user):
        return _forbidden()

    limit = min(int(request.args.get('limit', 100)), 500)
    include_test = request.args.get('include_test', '0').lower() in ('1', 'true', 'yes')
    month_ago = datetime.utcnow() - timedelta(days=30)

    last_receipt_sq = (
        db.session.query(
            Receipt.user_id.label('user_id'),
            func.max(Receipt.created_at).label('last_receipt_at'),
            func.count(Receipt.id).label('receipt_count'),
        )
        .filter(Receipt.is_deleted.is_(False))
        .group_by(Receipt.user_id)
        .subquery()
    )

    rows = (
        db.session.query(User, last_receipt_sq.c.last_receipt_at, last_receipt_sq.c.receipt_count)
        .outerjoin(last_receipt_sq, User.id == last_receipt_sq.c.user_id)
        .order_by(User.created_at.desc())
        .limit(limit * 3 if not include_test else limit)
        .all()
    )

    from models import BusinessProfile, StaffRole
    from utils.eligibility import declared_status

    reviewer_ids = {
        user_id for (user_id,) in db.session.query(StaffRole.user_id).filter(
            StaffRole.role == StaffRole.ROLE_REVIEWER, StaffRole.revoked_at.is_(None),
        ).all()
    }

    profiles = {
        p.user_id: p for p in BusinessProfile.query.filter(
            BusinessProfile.user_id.in_([u.id for u, _, _ in rows])
        ).all()
    } if rows else {}

    users = []
    for u, last_receipt_at, receipt_count in rows:
        kind = signup_kind(u.email)
        if not include_test and kind == 'test':
            continue

        plan = get_plan_summary(u)
        last_activity = last_receipt_at or u.updated_at or u.created_at
        users.append({
            'id': str(u.id),
            'email': u.email,
            'full_name': u.full_name,
            'signup_kind': kind,
            'subscription_status': u.subscription_status,
            'plan_tier': plan.get('tier'),
            'is_pilot': plan.get('is_pilot', False),
            'pilot_ends_at': plan.get('pilot_ends_at'),
            'is_reviewer': u.id in reviewer_ids,
            # From the business's own answers: eligible | not_eligible | unknown.
            'books_fit': declared_status(profiles.get(u.id)),
            'ai_scans_used_this_month': ai_scans_used(u.id),
            'receipt_count': int(receipt_count or 0),
            'signed_up_at': u.created_at.isoformat() if u.created_at else None,
            'last_activity_at': last_activity.isoformat() if last_activity else None,
            'active_last_30_days': bool(last_activity and last_activity >= month_ago),
            'stripe_customer_id': u.stripe_customer_id,
        })
        if len(users) >= limit:
            break

    return jsonify({
        'users': users,
        'count': len(users),
        'include_test': include_test,
    }), 200


# --------------------------------------------------------------------------
# Pilots and the close numbers
# --------------------------------------------------------------------------

def _target_user(user_id):
    try:
        return db.session.get(User, uuid.UUID(str(user_id)))
    except (ValueError, TypeError):
        return None


def _pilot_refused(exc):
    return jsonify({'error': 'Pilot not changed', 'message': str(exc), 'code': 'PILOT_NOT_ALLOWED',
                    'needs_override': getattr(exc, 'needs_override', False)}), 400


@admin_bp.route('/users/<user_id>/pilot', methods=['POST'])
@jwt_required()
def start_pilot(user_id):
    """Give a customer a plan for a fixed time, with no billing, and a reason."""
    admin = _current_user()
    if not is_admin(admin):
        return _forbidden()
    target = _target_user(user_id)
    if target is None:
        return jsonify({'error': 'Not found'}), 404

    body = request.get_json(silent=True) or {}
    try:
        grant = grant_pilot(target, body.get('tier', BOOKS), body.get('days'), body.get('reason'), admin.id,
                            override_reason=body.get('override_reason'))
    except PilotError as exc:
        return _pilot_refused(exc)
    return jsonify({'grant': grant.to_dict(), 'plan': get_plan_summary(target)}), 201


@admin_bp.route('/users/<user_id>/pilot', methods=['DELETE'])
@jwt_required()
def stop_pilot(user_id):
    admin = _current_user()
    if not is_admin(admin):
        return _forbidden()
    target = _target_user(user_id)
    if target is None:
        return jsonify({'error': 'Not found'}), 404

    try:
        end_pilot(target, (request.get_json(silent=True) or {}).get('reason'), admin.id)
    except PilotError as exc:
        return _pilot_refused(exc)
    return jsonify({'plan': get_plan_summary(target)}), 200


@admin_bp.route('/closes', methods=['GET'])
@jwt_required()
def close_numbers():
    """Minutes per close, and how every problem in every close ended."""
    from utils.close_metrics import close_metrics

    if not is_admin(_current_user()):
        return _forbidden()
    try:
        days = min(max(int(request.args.get('days', 90)), 1), 730)
    except (TypeError, ValueError):
        days = 90
    include_test = request.args.get('include_test', '0').lower() in ('1', 'true', 'yes')
    return jsonify(close_metrics(
        since=datetime.utcnow() - timedelta(days=days), include_test=include_test,
    )), 200


@admin_bp.route('/model-costs', methods=['GET'])
@jwt_required()
def model_costs():
    """What model calls cost, from the tokens each one used."""
    from utils.model_costs import cost_summary

    if not is_admin(_current_user()):
        return _forbidden()
    try:
        days = min(max(int(request.args.get('days', 30)), 1), 365)
    except (TypeError, ValueError):
        days = 30
    return jsonify(cost_summary(since=datetime.utcnow() - timedelta(days=days))), 200


@admin_bp.route('/bank-fetches', methods=['GET'])
@jwt_required()
def bank_fetches():
    """What bank data costs: fetches and their price per provider and per customer."""
    from models import BankFetch

    if not is_admin(_current_user()):
        return _forbidden()
    try:
        days = min(max(int(request.args.get('days', 30)), 1), 365)
    except (TypeError, ValueError):
        days = 30
    since = datetime.utcnow() - timedelta(days=days)
    rows = BankFetch.query.filter(BankFetch.fetched_at >= since).all()
    by_provider, by_user = {}, {}
    for r in rows:
        p = by_provider.setdefault(r.provider, {'provider': r.provider, 'fetches': 0, 'transactions': 0,
                                                'cost': 0.0, 'currency': r.currency, 'errors': 0, 'consent_expired': 0})
        p['fetches'] += 1
        p['transactions'] += r.transactions_added
        p['cost'] = round(p['cost'] + float(r.cost or 0), 4)
        if r.outcome == 'error':
            p['errors'] += 1
        if r.outcome == 'consent_expired':
            p['consent_expired'] += 1
        u = by_user.setdefault(str(r.user_id), {'user_id': str(r.user_id), 'fetches': 0, 'cost': 0.0, 'currency': r.currency})
        u['fetches'] += 1
        u['cost'] = round(u['cost'] + float(r.cost or 0), 4)
    return jsonify({
        'days': days,
        'providers': sorted(by_provider.values(), key=lambda p: -p['cost']),
        'customers': sorted(by_user.values(), key=lambda u: -u['cost'])[:50],
    }), 200


# --------------------------------------------------------------------------
# Reviewers
# --------------------------------------------------------------------------

def _staff_refused(exc):
    return jsonify({'error': 'Not changed', 'message': str(exc), 'code': 'STAFF_NOT_ALLOWED'}), 400


@admin_bp.route('/staff', methods=['GET'])
@jwt_required()
def staff():
    if not is_admin(_current_user()):
        return _forbidden()
    return jsonify({'reviewers': staff_directory()}), 200


@admin_bp.route('/users/<user_id>/reviewer', methods=['POST', 'DELETE'])
@jwt_required()
def reviewer_role(user_id):
    """Make someone a reviewer, or remove them, with a reason either way."""
    admin = _current_user()
    if not is_admin(admin):
        return _forbidden()
    target = _target_user(user_id)
    if target is None:
        return jsonify({'error': 'Not found'}), 404

    reason = (request.get_json(silent=True) or {}).get('reason')
    try:
        if request.method == 'POST':
            grant_reviewer(target, reason, admin.id)
        else:
            revoke_reviewer(target, reason, admin.id)
    except StaffError as exc:
        return _staff_refused(exc)
    return jsonify({'reviewers': staff_directory()}), 201 if request.method == 'POST' else 200


@admin_bp.route('/reviewers/<reviewer_id>/customers', methods=['POST'])
@jwt_required()
def assign_reviewer_customer(reviewer_id):
    admin = _current_user()
    if not is_admin(admin):
        return _forbidden()
    reviewer = _target_user(reviewer_id)
    customer = _target_user((request.get_json(silent=True) or {}).get('customer_id'))
    if reviewer is None or customer is None:
        return jsonify({'error': 'Not found'}), 404
    try:
        assign_customer(reviewer, customer, admin.id)
    except StaffError as exc:
        return _staff_refused(exc)
    return jsonify({'reviewers': staff_directory()}), 201


@admin_bp.route('/reviewers/<reviewer_id>/customers/<customer_id>', methods=['DELETE'])
@jwt_required()
def unassign_reviewer_customer(reviewer_id, customer_id):
    admin = _current_user()
    if not is_admin(admin):
        return _forbidden()
    reviewer, customer = _target_user(reviewer_id), _target_user(customer_id)
    if reviewer is None or customer is None:
        return jsonify({'error': 'Not found'}), 404
    try:
        unassign_customer(reviewer, customer, (request.get_json(silent=True) or {}).get('reason'), admin.id)
    except StaffError as exc:
        return _staff_refused(exc)
    return jsonify({'reviewers': staff_directory()}), 200
