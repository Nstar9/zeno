"""Early-access waitlist — Area 44 requires a work email."""

import uuid
from datetime import datetime

from flask import Blueprint, request, jsonify

from models import db, EarlyAccessLead
from utils.work_email import work_email_error

early_access_bp = Blueprint('early_access', __name__)

AREA44_SOURCES = frozenset({'area44', 'area44-page', 'area44-landing', 'area44-ai'})


@early_access_bp.route('/', methods=['POST', 'OPTIONS'])
def signup():
    if request.method == 'OPTIONS':
        return '', 200

    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip().lower()
    name = (data.get('name') or '').strip() or None
    company = (data.get('company') or '').strip() or None
    source = (data.get('source') or 'unknown').strip().lower()

    if not email:
        return jsonify({
            'error': 'Validation Error',
            'message': 'Email is required.',
        }), 400

    is_area44 = source in AREA44_SOURCES or source.startswith('area44')

    if is_area44:
        email_err = work_email_error(email)
        if email_err:
            return jsonify({
                'error': 'Work email required',
                'message': email_err,
                'code': 'WORK_EMAIL_REQUIRED',
            }), 400
        if not company:
            return jsonify({
                'error': 'Validation Error',
                'message': 'Company name is required for Area 44 early access.',
            }), 400

    existing = EarlyAccessLead.query.filter_by(email=email).first()
    if existing:
        # Don't leak whether they already signed up
        return jsonify({'message': 'Thanks — you\'re on the list.'}), 200

    lead = EarlyAccessLead(
        id=uuid.uuid4(),
        email=email,
        name=name,
        company=company,
        source=source,
        created_at=datetime.utcnow(),
    )
    db.session.add(lead)
    db.session.commit()

    return jsonify({'message': 'Thanks — you\'re on the list.'}), 201
