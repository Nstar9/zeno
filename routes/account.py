"""
Account-level privacy endpoints: full data export and account deletion.

These back the user's data-protection rights (DPDP "right to access" / GDPR
"right to access & erasure"):

  GET    /api/account/export   -> everything we hold on the user, as one JSON download
  DELETE /api/account          -> permanently erase the account and all its data
"""

import io
import json
import uuid
from datetime import datetime

from flask import Blueprint, request, jsonify, send_file
from flask_jwt_extended import jwt_required, get_jwt_identity
from utils.team import current_business_id

from models import db, User, Receipt, Category, Budget, RiskEvent, RiskScore, RiskCase, RiskCaseFeedback

from utils.storage import delete_receipt, user_storage_bytes

account_bp = Blueprint('account', __name__)


@account_bp.route('/plan', methods=['GET', 'OPTIONS'])
@jwt_required()
def get_plan():
    """Current plan tier and AI scan usage for the authenticated user."""
    if request.method == 'OPTIONS':
        return '', 200

    user, err = _get_current_user()
    if err:
        return err

    from utils.plan_limits import get_plan_summary

    return jsonify(get_plan_summary(user)), 200


def _get_current_user():
    """Resolve the authenticated user, or (None, error_response)."""
    user_id = current_business_id()
    if not user_id:
        return None, (jsonify({'error': 'Unauthorized', 'message': 'Authentication required'}), 401)
    try:
        user = db.session.get(User, uuid.UUID(str(user_id)))
    except (ValueError, TypeError):
        return None, (jsonify({'error': 'Unauthorized'}), 401)
    if not user:
        return None, (jsonify({'error': 'User not found'}), 404)
    return user, None


def _build_export(user):
    """Assemble a plain-dict snapshot of everything tied to this user."""
    receipts = Receipt.query.filter_by(user_id=user.id).all()
    categories = Category.query.filter_by(user_id=user.id).all()
    budgets = Budget.query.filter_by(user_id=user.id).all()
    risk_events = RiskEvent.query.filter_by(user_id=user.id).all()
    risk_scores = RiskScore.query.filter_by(user_id=user.id).all()
    risk_cases = RiskCase.query.filter_by(user_id=user.id).all()
    risk_feedback = RiskCaseFeedback.query.filter_by(user_id=user.id).all()

    return {
        'export_generated_at': datetime.utcnow().isoformat() + 'Z',
        'notice': (
            'This file contains all personal data Zeno holds for your account. '
            'Receipt image links, if present, are private and may expire.'
        ),
        'account': {
            'id': str(user.id),
            'email': user.email,
            'full_name': user.full_name,
            'subscription_status': user.subscription_status,
            'created_at': user.created_at.isoformat() if user.created_at else None,
            'updated_at': user.updated_at.isoformat() if user.updated_at else None,
        },
        'receipts': [r.to_dict() for r in receipts],
        'categories': [c.to_dict() for c in categories],
        'budgets': [b.to_dict() for b in budgets],
        'risk_events': [e.to_dict() for e in risk_events],
        'risk_scores': [s.to_dict() for s in risk_scores],
        'risk_cases': [c.to_dict() for c in risk_cases],
        'risk_case_feedback': [f.to_dict() for f in risk_feedback],
    }


def _whatsapp_state(user):
    from utils.messaging import WhatsAppChannel

    return {
        'number': user.whatsapp_number,
        'opted_in_at': user.whatsapp_opt_in_at.isoformat() + 'Z' if user.whatsapp_opt_in_at else None,
        # Whether Zeno can send WhatsApp at all yet. The customer can opt in
        # before it can; the screen says which.
        'available': WhatsAppChannel().configured(),
    }


@account_bp.route('/whatsapp', methods=['GET'])
@jwt_required()
def get_whatsapp():
    user, err = _get_current_user()
    if err:
        return err
    return jsonify(_whatsapp_state(user)), 200


@account_bp.route('/whatsapp', methods=['PUT'])
@jwt_required()
def set_whatsapp():
    """Opt in to WhatsApp messages about the books.

    Consent must be given explicitly, every time a number is set: Meta
    requires it, and a number typed without it is not permission.
    """
    from utils.messaging import normalize_phone

    user, err = _get_current_user()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    if payload.get('consent') is not True:
        return jsonify({
            'error': 'Consent required',
            'message': 'Tick the box to agree to WhatsApp messages from Zeno.',
            'code': 'CONSENT_REQUIRED',
        }), 400
    number = normalize_phone(payload.get('number'))
    if number is None:
        return jsonify({
            'error': 'Invalid number',
            'message': 'Enter your number with its country code, like +91 98123 45678.',
            'code': 'INVALID_PHONE',
        }), 400

    user.whatsapp_number = number
    user.whatsapp_opt_in_at = datetime.utcnow()
    db.session.commit()
    return jsonify(_whatsapp_state(user)), 200


@account_bp.route('/whatsapp', methods=['DELETE'])
@jwt_required()
def remove_whatsapp():
    user, err = _get_current_user()
    if err:
        return err
    user.whatsapp_number = None
    user.whatsapp_opt_in_at = None
    db.session.commit()
    return jsonify(_whatsapp_state(user)), 200


@account_bp.route('/business-profile', methods=['GET'])
@jwt_required()
def get_business_profile():
    """The business's answers, and whether Zeno Books fits it."""
    from utils.eligibility import books_fit

    user, err = _get_current_user()
    if err:
        return err
    return jsonify(books_fit(user)), 200


@account_bp.route('/business-profile', methods=['PUT'])
@jwt_required()
def save_business_profile():
    from utils.eligibility import EligibilityError, books_fit, save_profile

    user, err = _get_current_user()
    if err:
        return err
    try:
        save_profile(user, request.get_json(silent=True) or {})
    except EligibilityError as exc:
        return jsonify({'error': 'Check your answers', 'message': str(exc), 'code': 'INVALID_PROFILE'}), 400
    return jsonify(books_fit(user)), 200


def _tds_year(user):
    from utils.tax import current_tax_year, jurisdiction_for

    raw = request.args.get('year') or (request.get_json(silent=True) or {}).get('year') \
        or request.form.get('year')
    try:
        return int(raw) if raw else current_tax_year(jurisdiction_for(user.id))
    except (TypeError, ValueError):
        return None


def _tds_refused(exc):
    return jsonify({'error': 'Not recorded', 'message': str(exc), 'code': 'TDS_NOT_RECORDED'}), 400


@account_bp.route('/tds', methods=['GET'])
@jwt_required()
def get_tds():
    """Tax a customer's clients withheld this year, from Form 26AS or typed in."""
    from utils.tds import credits_for

    user, err = _get_current_user()
    if err:
        return err
    year = _tds_year(user)
    if year is None:
        return jsonify({'error': 'Invalid year'}), 400
    return jsonify(credits_for(user.id, year)), 200


@account_bp.route('/tds', methods=['POST'])
@jwt_required()
def add_tds():
    from utils.tds import TdsError, add_manual_credit, credits_for

    user, err = _get_current_user()
    if err:
        return err
    body = request.get_json(silent=True) or {}
    year = _tds_year(user)
    if year is None:
        return jsonify({'error': 'Invalid year'}), 400
    try:
        add_manual_credit(user, year, body.get('deductor_name'), body.get('tds_deducted'),
                          body.get('amount_paid'), body.get('section'))
    except TdsError as exc:
        return _tds_refused(exc)
    return jsonify(credits_for(user.id, year)), 201


@account_bp.route('/tds/import', methods=['POST'])
@jwt_required()
def import_tds():
    """Read a Form 26AS export -- a file, or its text pasted in."""
    from utils.tds import TdsError, credits_for, import_form26as

    user, err = _get_current_user()
    if err:
        return err
    year = _tds_year(user)
    if year is None:
        return jsonify({'error': 'Invalid year'}), 400
    upload = request.files.get('file')
    content = upload.read() if upload else (request.get_json(silent=True) or {}).get('text') or request.form.get('text')
    if not content:
        return jsonify({'error': 'Nothing to read', 'message': 'Upload the Form 26AS text or CSV file, or paste its contents.'}), 400
    try:
        result = import_form26as(user, content, year)
    except TdsError as exc:
        return _tds_refused(exc)
    return jsonify({**result, 'credits': credits_for(user.id, year)}), 200


@account_bp.route('/tds/<credit_id>', methods=['DELETE'])
@jwt_required()
def delete_tds(credit_id):
    from utils.tds import credits_for, remove_credit

    user, err = _get_current_user()
    if err:
        return err
    year = _tds_year(user)
    if not remove_credit(user, credit_id):
        return jsonify({'error': 'Not found'}), 404
    return jsonify(credits_for(user.id, year)), 200


@account_bp.route('/export', methods=['GET', 'OPTIONS'])
@jwt_required(optional=True)
def export_account_data():
    """Download all of the user's data as a single JSON file."""
    if request.method == 'OPTIONS':
        return '', 200

    user, error = _get_current_user()
    if error:
        return error

    payload = _build_export(user)
    buffer = io.BytesIO(json.dumps(payload, indent=2, ensure_ascii=False).encode('utf-8'))
    buffer.seek(0)

    filename = f"zeno-data-export-{datetime.utcnow().strftime('%Y%m%d')}.json"
    return send_file(
        buffer,
        mimetype='application/json',
        as_attachment=True,
        download_name=filename,
    )


@account_bp.route('/storage', methods=['GET', 'OPTIONS'])
@jwt_required(optional=True)
def storage_usage():
    """Real storage figures for the account: receipt count + bytes stored in S3."""
    if request.method == 'OPTIONS':
        return '', 200

    user, error = _get_current_user()
    if error:
        return error

    receipt_count = Receipt.query.filter_by(user_id=user.id, is_deleted=False).count()
    storage_bytes = user_storage_bytes(user.id)

    return jsonify({
        'receipt_count': receipt_count,
        'storage_bytes': storage_bytes,
    }), 200


@account_bp.route('', methods=['DELETE', 'OPTIONS'])
@account_bp.route('/', methods=['DELETE', 'OPTIONS'])
def delete_account():
    """
    Permanently delete the account and everything attached to it.

    Requires the user to re-type their exact email as `confirm_email` so a
    stray request can't wipe an account. Receipt image files are removed from
    S3, then the user row is hard-deleted — the ON DELETE CASCADE / cascade
    relationships take care of receipts, categories, budgets, and all risk_*
    rows.
    """
    if request.method == 'OPTIONS':
        return '', 200

    # Auth is enforced manually so we can keep OPTIONS open for CORS preflight.
    @jwt_required()
    def _guarded():
        user, error = _get_current_user()
        if error:
            return error

        data = request.get_json(silent=True) or {}
        confirm = (data.get('confirm_email') or '').strip().lower()
        if confirm != (user.email or '').lower():
            return jsonify({
                'error': 'Confirmation failed',
                'message': 'Type your account email exactly to confirm deletion.'
            }), 400

        # Collect image keys before the rows disappear.
        image_urls = [
            r.image_url for r in Receipt.query.filter_by(user_id=user.id).all()
            if r.image_url and not r.image_url.startswith('placeholder')
        ]

        try:
            db.session.delete(user)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            print(f"Account deletion failed: {e}")
            return jsonify({'error': 'Deletion failed', 'message': 'Could not delete account.'}), 500

        # Best-effort cleanup of stored receipt images (DB is already gone).
        for url in image_urls:
            delete_receipt(url)

        return jsonify({
            'message': 'Your account and all associated data have been permanently deleted.'
        }), 200

    return _guarded()
