"""Email receipt forwarding routes
Handles incoming emails with receipt attachments
"""
import os
import uuid
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from utils.team import current_business_id
from models import db, User
from utils.email_processor import process_email_receipt, generate_email_address
from utils.plan_limits import TAX, has_tier, tier_required_error

email_receipts_bp = Blueprint('email_receipts', __name__)


def _inbound_active():
    return bool(current_app.config.get('RECEIPT_EMAIL_INBOUND_ENABLED'))


def _forwarding_instructions(forward_email):
    return [
        'Copy your personal Zeno address below.',
        'In Gmail/Outlook, open a receipt email (Uber, Amazon, SaaS invoice, etc.).',
        f'Forward it to {forward_email} — or set up an auto-forward rule for receipts.',
        'Zeno extracts the receipt and adds it to Expenses (usually within a minute).',
    ]


@email_receipts_bp.route('/webhook', methods=['POST'])
def email_webhook():
    """
    Webhook endpoint for email service (Resend, SendGrid, etc.)
    Receives incoming emails and processes receipt attachments
    """
    try:
        if request.is_json:
            data = request.get_json()

            if 'record' in data and data['record'].get('type') == 'email.received':
                email_data = data['record'].get('raw')
                if not email_data:
                    return jsonify({'error': 'No email data in webhook'}), 400

                import base64
                email_bytes = base64.b64decode(email_data)
                result = process_email_receipt(email_bytes)

                return jsonify({
                    'message': 'Email processed',
                    'processed': result['processed'],
                    'receipts': result['receipts'],
                    'errors': result['errors']
                }), 200

        elif request.data:
            email_data = request.data
            result = process_email_receipt(email_data)

            return jsonify({
                'message': 'Email processed',
                'processed': result['processed'],
                'receipts': result['receipts'],
                'errors': result['errors']
            }), 200

        return jsonify({
            'error': 'Invalid request format',
            'message': 'Expected JSON with email data or raw email in body'
        }), 400

    except Exception as e:
        print(f"❌ Email webhook error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@email_receipts_bp.route('/address', methods=['GET'])
@jwt_required()
def get_receipt_email_address():
    """Get the unique Pro forwarding address and setup instructions."""
    try:
        user_id = current_business_id()
        user = db.session.get(User, uuid.UUID(str(user_id)))

        if not user:
            return jsonify({'error': 'User not found'}), 404

        domain = current_app.config.get('RECEIPT_EMAIL_DOMAIN', 'receipts.zeno.example.com')
        plan_err = tier_required_error(user, 'Email receipt forwarding', TAX)

        if plan_err:
            plan_err.update({
                'pro_required': True,  # legacy key, kept for older clients
                'inbound_active': _inbound_active(),
                'domain': domain,
            })
            return jsonify(plan_err), 403

        receipt_email = generate_email_address(user_id)
        inbound_active = _inbound_active()

        return jsonify({
            'email': receipt_email,
            'domain': domain,
            'inbound_active': inbound_active,
            'status': 'active' if inbound_active else 'address_ready',
            'status_message': (
                'Forwarding is live — send a receipt email to test it.'
                if inbound_active else
                'Your address is ready. Inbound processing is being enabled on our side; '
                'you can save this address now and forwards will process once live.'
            ),
            'instructions': _forwarding_instructions(receipt_email),
            'tip': 'Tip: add this address as a contact named “Zeno Receipts” for one-tap forwarding.',
        }), 200

    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500


@email_receipts_bp.route('/test', methods=['POST'])
@jwt_required()
def test_email_processing():
    """Test endpoint for email processing with sample email data."""
    try:
        user_id = current_business_id()
        data = request.get_json()

        email_data = data.get('email_data')
        if not email_data:
            return jsonify({'error': 'email_data is required'}), 400

        result = process_email_receipt(email_data, user_id=uuid.UUID(str(user_id)))

        return jsonify({
            'message': 'Test email processed',
            'processed': result['processed'],
            'receipts': result['receipts'],
            'errors': result['errors']
        }), 200

    except Exception as e:
        return jsonify({
            'error': 'Internal Server Error',
            'message': str(e)
        }), 500
