"""A year of books, shared with an accountant.

Owner endpoints (signed in, Zeno Tax):
    POST   /api/accountant-shares              make a link; the only response that ever holds it
    GET    /api/accountant-shares              the owner's links and how they have been used
    DELETE /api/accountant-shares/<id>         turn a link off
    GET    /api/accountant-shares/<id>/views   each use of a link

The accountant's endpoints (no sign-in; token in the X-Share-Token header):
    GET    /api/shared/books                   the year
    GET    /api/shared/books.xlsx              the workbook
    GET    /api/shared/receipts?page=N         receipts, with short-lived document links

Unknown and someone-else's tokens look identical (404). A link that has been
turned off, has expired, or whose owner's plan has lapsed says so (410).
Rules in utils/accountant_shares.
"""

import uuid

from flask import Blueprint, jsonify, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required
from utils.team import current_business_id

from models import db, AccountantShare, User
from utils.accountant_shares import (
    ACTION_DOWNLOADED, ACTION_OPENED, ACTION_RECEIPTS, DEFAULT_DAYS, ShareError, ShareGone,
    create_share, ensure_available, find_share, owner_view, record_use, revoke_share,
    share_link, shared_books, shared_receipts,
)
from utils.plan_limits import TAX, tier_required_error

accountant_shares_bp = Blueprint('accountant_shares', __name__)

TOKEN_HEADER = 'X-Share-Token'


def _private(response, status=None):
    if status is not None:
        response.status_code = status
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Robots-Tag'] = 'noindex'
    return response


def _caller():
    try:
        return db.session.get(User, uuid.UUID(str(current_business_id())))
    except (ValueError, TypeError):
        return None


def _own_share(user, share_id):
    try:
        share = db.session.get(AccountantShare, uuid.UUID(str(share_id)))
    except (ValueError, TypeError):
        return None
    return share if share is not None and share.user_id == user.id else None


# --------------------------------------------------------------------------
# The owner
# --------------------------------------------------------------------------

@accountant_shares_bp.route('/accountant-shares', methods=['POST'])
@jwt_required()
def create():
    user = _caller()
    if user is None:
        return jsonify({'error': 'Unauthorized'}), 401
    denied = tier_required_error(user, 'Sharing your books with an accountant', TAX)
    if denied:
        return jsonify(denied), 403

    body = request.get_json(silent=True) or {}
    try:
        share, token = create_share(user, body.get('year'), body.get('label'), body.get('days', DEFAULT_DAYS))
    except ShareError as exc:
        return jsonify({'error': 'Link not created', 'message': str(exc), 'code': 'SHARE_NOT_ALLOWED'}), 400
    return _private(jsonify({'share': owner_view(share), 'link': share_link(token)}), 201)


@accountant_shares_bp.route('/accountant-shares', methods=['GET'])
@jwt_required()
def list_shares():
    user = _caller()
    if user is None:
        return jsonify({'error': 'Unauthorized'}), 401
    shares = AccountantShare.query.filter_by(user_id=user.id).order_by(AccountantShare.created_at.desc()).all()
    return jsonify({'shares': [owner_view(s) for s in shares]}), 200


@accountant_shares_bp.route('/accountant-shares/<share_id>', methods=['DELETE'])
@jwt_required()
def turn_off(share_id):
    user = _caller()
    share = _own_share(user, share_id) if user else None
    if share is None:
        return jsonify({'error': 'Not found'}), 404
    revoke_share(share)
    return jsonify({'share': owner_view(share)}), 200


@accountant_shares_bp.route('/accountant-shares/<share_id>/views', methods=['GET'])
@jwt_required()
def uses(share_id):
    user = _caller()
    share = _own_share(user, share_id) if user else None
    if share is None:
        return jsonify({'error': 'Not found'}), 404
    views = share.views.order_by(db.desc('at')).limit(200).all()
    return jsonify({'views': [
        {'action': v.action, 'at': v.at.isoformat() + 'Z', 'visitor': v.visitor} for v in views
    ]}), 200


# --------------------------------------------------------------------------
# The accountant
# --------------------------------------------------------------------------

def _open_share():
    """(share, owner, None) for a working link, or (None, None, response)."""
    share = find_share((request.headers.get(TOKEN_HEADER) or '').strip())
    if share is None:
        return None, None, _private(jsonify({
            'error': 'Not found',
            'message': 'This link does not work. Ask the person who sent it for a new one.',
        }), 404)
    try:
        owner = ensure_available(share)
    except ShareGone as exc:
        return None, None, _private(jsonify({
            'error': 'Link no longer works', 'message': str(exc), 'code': 'SHARE_GONE',
        }), 410)
    return share, owner, None


def _visitor():
    forwarded = request.headers.get('X-Forwarded-For') or request.remote_addr or ''
    return forwarded.split(',')[0].strip(), request.headers.get('User-Agent', '')


@accountant_shares_bp.route('/shared/books', methods=['GET'])
def shared_year():
    share, owner, refused = _open_share()
    if refused:
        return refused
    data = shared_books(share, owner)
    record_use(share, ACTION_OPENED, *_visitor())
    return _private(jsonify(data))


@accountant_shares_bp.route('/shared/books.xlsx', methods=['GET'])
def shared_workbook():
    from utils.accountant_package import build_accountant_package

    share, owner, refused = _open_share()
    if refused:
        return refused
    stream = build_accountant_package(owner, share.year)
    # Recorded after the workbook is built, so a failure is not counted as a download.
    record_use(share, ACTION_DOWNLOADED, *_visitor())
    return _private(send_file(
        stream,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=f'accountant-package-{share.year}.xlsx',
    ))


@accountant_shares_bp.route('/shared/receipts', methods=['GET'])
def shared_receipt_page():
    share, owner, refused = _open_share()
    if refused:
        return refused
    data = shared_receipts(share, owner, request.args.get('page', 1))
    record_use(share, ACTION_RECEIPTS, *_visitor())
    return _private(jsonify(data))
