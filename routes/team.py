"""The people in a business's books.

Owner (signed in, acting in their own books):
    GET    /api/team                    everyone invited or active
    POST   /api/team/invites            {email, role}; the only response that carries the link
    DELETE /api/team/members/<id>       remove someone, or withdraw an invite

Anyone signed in:
    GET    /api/team/memberships        the businesses they can act in
    POST   /api/team/leave              {business_id}

The invited person:
    GET    /api/team/invite             who invited them, to what (X-Join-Token; no sign-in)
    POST   /api/team/accept             {token} -- signed in as the invited address

Rules in utils/team.
"""

import uuid

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from models import db, User
from utils.team import (
    JOIN_HEADER, ROLE_OWNER, TeamError, accept, current_role, find_invite, invite, invite_view, leave,
    memberships_for, revoke, team_for,
)

team_bp = Blueprint('team', __name__)


def _caller():
    try:
        return db.session.get(User, uuid.UUID(str(get_jwt_identity())))
    except (ValueError, TypeError):
        return None


def _error(exc):
    return jsonify({'error': 'Not allowed', 'message': str(exc), 'code': getattr(exc, 'code', 'TEAM')}), \
        getattr(exc, 'status', 400)


def _owner_only():
    if current_role() != ROLE_OWNER:
        return jsonify({'error': 'Owner only', 'message': 'Only the owner of the business can change who works in it.',
                        'code': 'OWNER_ONLY'}), 403
    return None


def _private(response, status=None):
    if status is not None:
        response.status_code = status
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response


@team_bp.route('', methods=['GET'])
@team_bp.route('/', methods=['GET'])
@jwt_required()
def list_team():
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    err = _owner_only()
    if err:
        return err
    return jsonify({'members': team_for(user)}), 200


@team_bp.route('/invites', methods=['POST'])
@jwt_required()
def send_invite():
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    err = _owner_only()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    try:
        membership, link = invite(user, data.get('email'), data.get('role'))
    except TeamError as exc:
        return _error(exc)
    return _private(jsonify({'member': membership.to_dict(), 'link': link}), 201)


@team_bp.route('/members/<membership_id>', methods=['DELETE'])
@jwt_required()
def remove_member(membership_id):
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    err = _owner_only()
    if err:
        return err
    try:
        revoke(user, membership_id)
    except TeamError as exc:
        return _error(exc)
    return jsonify({'members': team_for(user)}), 200


@team_bp.route('/memberships', methods=['GET'])
@jwt_required()
def list_memberships():
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    return jsonify({'memberships': memberships_for(user)}), 200


@team_bp.route('/leave', methods=['POST'])
@jwt_required()
def leave_business():
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    try:
        leave(user, (request.get_json(silent=True) or {}).get('business_id'))
    except TeamError as exc:
        return _error(exc)
    return jsonify({'memberships': memberships_for(user)}), 200


@team_bp.route('/invite', methods=['GET'])
def show_invite():
    membership = find_invite(request.headers.get(JOIN_HEADER, ''))
    if membership is None:
        return _private(jsonify({'error': 'Not found', 'message': 'This invite link does not work. Ask for a new one.'}), 404)
    try:
        return _private(jsonify({'invite': invite_view(membership)}), 200)
    except TeamError as exc:
        return _private(jsonify({'error': 'Gone', 'message': str(exc), 'code': 'INVITE_GONE'}), 410)


@team_bp.route('/accept', methods=['POST'])
@jwt_required()
def accept_invite():
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    try:
        membership = accept((request.get_json(silent=True) or {}).get('token'), user)
    except TeamError as exc:
        return _error(exc)
    return jsonify({'business_id': str(membership.business_id), 'role': membership.role,
                    'memberships': memberships_for(user)}), 200
