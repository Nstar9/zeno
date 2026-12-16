"""Bank connection + transaction routes (the catch feature).

Flow:
    POST /api/bank/link-token      -> token for the Plaid Link UI
    POST /api/bank/exchange        -> swap public_token, store connection, first sync
    POST /api/bank/sync            -> incremental sync + re-run matching
    GET  /api/bank/connections     -> list linked banks
    DELETE /api/bank/connections/<id>
    GET  /api/bank/transactions    -> list charges (?status=unmatched for the catch queue)
    POST /api/bank/transactions/<id>/dismiss   -> "this charge needs no receipt"
    POST /api/bank/transactions/<id>/match     -> manually link a receipt
"""
import uuid
from datetime import datetime

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from utils.team import current_business_id

from models import db, BankConnection, BankTransaction, Receipt, User
from utils import plaid_client
from utils.crypto import encrypt_token, decrypt_token
from utils.transaction_matcher import match_user_transactions
from utils.bank_providers import (
    BankProviderError,
    ConsentExpired,
    default_provider_for_country,
    get_provider,
    providers_for_country,
)
from utils.income import FLOW_TYPES, classify_user_transactions, set_flow_type
from utils.plan_limits import TAX, has_tier, tier_required_error

bank_bp = Blueprint('bank', __name__)


def _current_user():
    try:
        return User.query.get(_user_uuid())
    except (ValueError, TypeError):
        return None


def _pro_or_403(user, feature):
    err = tier_required_error(user, feature, TAX)
    if err:
        return jsonify(err), 403
    return None


def _user_uuid():
    return uuid.UUID(str(current_business_id()))


def _sync_connection(connection, force=False):
    """Pull new transactions for one connection and upsert them.

    Provider-agnostic: whichever provider owns this connection returns
    normalised transactions, so this function is identical for Plaid, an
    Account Aggregator, or anything added later.
    """
    provider = get_provider(connection.provider or 'plaid')
    if not provider.supports_incremental_sync:
        return 0    # statement uploads push data in; there is nothing to poll

    # A provider that bills per fetch is fetched on its own schedule unless
    # the customer asked. Plaid polls for free and has no interval.
    interval = getattr(provider, 'min_sync_interval', None)
    if interval and not force and connection.last_synced_at and connection.last_synced_at + interval > datetime.utcnow():
        return 0

    from models import BankFetch

    fetch = BankFetch(user_id=connection.user_id, connection_id=connection.id, provider=provider.id,
                      cost=getattr(provider, 'fetch_cost', 0.0) or 0.0,
                      currency=getattr(provider, 'fetch_currency', 'USD'), forced=bool(force))
    credentials = decrypt_token(connection.access_token_encrypted)
    try:
        result = provider.sync(credentials, connection.sync_cursor)
    except ConsentExpired:
        # Not an error to retry: the customer has to approve again. Say so
        # on the connection, and keep the fetch on the record.
        connection.status = 'consent_expired'
        fetch.outcome = 'consent_expired'
        db.session.add(fetch)
        db.session.commit()
        raise
    except Exception:
        fetch.outcome = 'error'
        db.session.add(fetch)
        db.session.commit()
        raise

    for txn in result.added:
        exists = BankTransaction.query.filter_by(
            external_transaction_id=txn.external_id
        ).first()
        if exists:
            continue
        db.session.add(BankTransaction(
            user_id=connection.user_id,
            connection_id=connection.id,
            provider=provider.id,
            **txn.as_row(),
        ))

    if result.removed:
        # Not a bulk query-level DELETE any more. That form never reaches the
        # flush hook, so it would have silently deleted transactions from a
        # month a reviewer had already signed off -- the one path around the
        # period lock. Rows in a closed month are kept; a bank retracting a
        # transaction after the close is a change to reviewed books, and it
        # stays visible rather than vanishing.
        from utils.close import closed_ranges, in_closed_range

        locked = closed_ranges(connection.user_id)
        for txn in BankTransaction.query.filter(
            BankTransaction.external_transaction_id.in_(result.removed)
        ).all():
            if not in_closed_range(locked, txn.date):
                db.session.delete(txn)

    connection.sync_cursor = result.cursor
    connection.last_synced_at = datetime.utcnow()
    connection.status = 'active'
    fetch.transactions_added = len(result.added)
    fetch.outcome = 'pending' if 'pending_session' in (result.cursor or '') else 'ok'
    db.session.add(fetch)
    db.session.commit()

    # Work out which of these are business income. Safe to re-run after every
    # sync: anything the customer has classified themselves is left alone.
    classify_user_transactions(connection.user_id)
    from utils.invoices import match_deposits

    match_deposits(connection.user_id)

    return len(result.added)


@bank_bp.route('/link-token', methods=['POST'])
@jwt_required()
def create_link_token():
    user = _current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    blocked = _pro_or_403(user, 'Bank sync')
    if blocked:
        return blocked

    provider_id = request.args.get('provider') or (request.get_json(silent=True) or {}).get('provider')
    provider = get_provider(provider_id) if provider_id else default_provider_for_country(
        request.args.get('country') or 'US'
    )

    if provider is None or not provider.is_configured():
        return jsonify({
            'error': 'Bank connections not configured',
            'message': (
                'Direct bank connection is not available for your country yet. '
                'You can upload a statement instead.'
            ),
            'code': 'PROVIDER_UNAVAILABLE',
            'fallback': 'file',
        }), 503

    body = request.get_json(silent=True) or {}
    try:
        start = provider.begin_connection(_user_uuid(), mobile=body.get('mobile'), vua=body.get('vua'),
                                          redirect_url=body.get('redirect_url'))
    except BankProviderError as e:
        return jsonify({'error': 'Could not start', 'message': str(e)}), 400
    except Exception as e:
        return jsonify({'error': 'Failed to create link token', 'message': str(e)}), 502

    return jsonify({
        'provider': provider.id,
        'kind': start.kind,
        # Kept for the existing Plaid Link frontend, which expects this key.
        'link_token': start.value if start.kind == 'link_token' else None,
        'value': start.value,
        **start.extra,
    }), 200


@bank_bp.route('/exchange', methods=['POST'])
@jwt_required()
def exchange_token():
    user = _current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    blocked = _pro_or_403(user, 'Bank sync')
    if blocked:
        return blocked

    data = request.get_json(silent=True) or {}
    if not data.get('public_token') and not data.get('consent_id'):
        return jsonify({'error': 'public_token or consent_id is required'}), 400

    provider = get_provider(data.get('provider') or 'plaid')

    try:
        result = provider.complete_connection(data)
    except BankProviderError as e:
        return jsonify({'error': 'Could not connect', 'message': str(e)}), 400
    except Exception as e:
        return jsonify({'error': 'Token exchange failed', 'message': str(e)}), 502

    existing = BankConnection.query.filter_by(external_item_id=result.external_item_id).first()
    if existing:
        return jsonify({'error': 'This bank account is already connected'}), 409

    connection = BankConnection(
        user_id=_user_uuid(),
        provider=provider.id,
        external_item_id=result.external_item_id,
        access_token_encrypted=encrypt_token(result.credentials),
        institution_name=data.get('institution_name') or result.institution_name,
    )
    db.session.add(connection)
    db.session.commit()

    # First sync + matching pass so the user sees results immediately
    try:
        added = _sync_connection(connection)
        match_results = match_user_transactions(connection.user_id)
    except Exception as e:
        connection.status = 'error'
        db.session.commit()
        return jsonify({
            'connection': connection.to_dict(),
            'warning': f'Connected, but first sync failed: {e}'
        }), 201

    return jsonify({
        'connection': connection.to_dict(),
        'transactions_added': added,
        **match_results,
    }), 201


@bank_bp.route('/sync', methods=['POST'])
@jwt_required()
def sync_all():
    user = _current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    blocked = _pro_or_403(user, 'Bank sync')
    if blocked:
        return blocked

    user_id = _user_uuid()
    connections = BankConnection.query.filter_by(user_id=user_id, status='active').all()
    if not connections:
        return jsonify({'error': 'No active bank connections'}), 404

    added = 0
    errors = []
    for connection in connections:
        try:
            added += _sync_connection(connection, force=True)
        except ConsentExpired as e:
            errors.append({'connection_id': str(connection.id), 'message': str(e), 'code': 'CONSENT_EXPIRED'})
        except Exception as e:
            connection.status = 'error'
            db.session.commit()
            errors.append({'connection_id': str(connection.id), 'message': str(e)})

    match_results = match_user_transactions(user_id)
    response = {'transactions_added': added, **match_results}
    if errors:
        response['errors'] = errors
    return jsonify(response), 200


@bank_bp.route('/connections', methods=['GET'])
@jwt_required()
def list_connections():
    connections = BankConnection.query.filter_by(user_id=_user_uuid()).all()
    return jsonify({'connections': [c.to_dict() for c in connections]}), 200


@bank_bp.route('/connections/<connection_id>', methods=['DELETE'])
@jwt_required()
def delete_connection(connection_id):
    connection = BankConnection.query.filter_by(
        id=uuid.UUID(connection_id), user_id=_user_uuid()
    ).first()
    if not connection:
        return jsonify({'error': 'Connection not found'}), 404
    db.session.delete(connection)  # cascades to its transactions
    db.session.commit()
    return jsonify({'message': 'Bank disconnected'}), 200


@bank_bp.route('/transactions', methods=['GET'])
@jwt_required()
def list_transactions():
    query = BankTransaction.query.filter_by(user_id=_user_uuid())
    status = request.args.get('status')
    if status:
        if status not in ('unmatched', 'matched', 'dismissed'):
            return jsonify({'error': 'Invalid status'}), 400
        query = query.filter_by(match_status=status)
    limit = min(int(request.args.get('limit', 50)), 200)
    transactions = query.order_by(BankTransaction.date.desc()).limit(limit).all()
    return jsonify({'transactions': [t.to_dict() for t in transactions]}), 200


@bank_bp.route('/transactions/<transaction_id>/dismiss', methods=['POST'])
@jwt_required()
def dismiss_transaction(transaction_id):
    txn = BankTransaction.query.filter_by(
        id=uuid.UUID(transaction_id), user_id=_user_uuid()
    ).first()
    if not txn:
        return jsonify({'error': 'Transaction not found'}), 404
    txn.match_status = 'dismissed'
    txn.matched_receipt_id = None
    txn.match_confidence = None
    db.session.commit()
    return jsonify({'transaction': txn.to_dict()}), 200


@bank_bp.route('/transactions/<transaction_id>/match', methods=['POST'])
@jwt_required()
def match_transaction(transaction_id):
    data = request.get_json(silent=True) or {}
    receipt_id = data.get('receipt_id')
    if not receipt_id:
        return jsonify({'error': 'receipt_id is required'}), 400

    user_id = _user_uuid()
    txn = BankTransaction.query.filter_by(
        id=uuid.UUID(transaction_id), user_id=user_id
    ).first()
    receipt = Receipt.query.filter_by(
        id=uuid.UUID(receipt_id), user_id=user_id, is_deleted=False
    ).first()
    if not txn or not receipt:
        return jsonify({'error': 'Transaction or receipt not found'}), 404

    txn.matched_receipt_id = receipt.id
    txn.match_status = 'matched'
    txn.match_confidence = 1.0  # user said so
    db.session.commit()
    return jsonify({'transaction': txn.to_dict()}), 200


@bank_bp.route('/subscriptions', methods=['GET'])
@jwt_required()
def list_subscriptions():
    """Recurring charges detected in the user's synced bank activity."""
    from utils.subscription_detector import detect_subscriptions
    subscriptions = detect_subscriptions(_user_uuid())
    return jsonify({'subscriptions': subscriptions}), 200


@bank_bp.route('/transactions/<transaction_id>/flow', methods=['PATCH', 'OPTIONS'])
@jwt_required()
def update_transaction_flow(transaction_id):
    """Let the customer say what a transaction actually is.

    Their answer is final: flow_source becomes 'user' and no later sync
    reclassifies it. This is the correction loop that makes the tax estimate
    converge on the truth.
    """
    if request.method == 'OPTIONS':
        return '', 200

    user = _current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401

    blocked = _pro_or_403(user, 'Income review')
    if blocked:
        return blocked

    flow_type = (request.get_json(silent=True) or {}).get('flow_type')
    if flow_type not in FLOW_TYPES:
        return jsonify({
            'error': 'Unknown type',
            'message': f'flow_type must be one of: {", ".join(FLOW_TYPES)}.',
            'code': 'UNKNOWN_FLOW_TYPE',
        }), 400

    try:
        txn = BankTransaction.query.filter_by(
            id=uuid.UUID(str(transaction_id)), user_id=user.id
        ).first()
    except (ValueError, TypeError):
        txn = None

    if not txn:
        return jsonify({'error': 'Not found'}), 404

    set_flow_type(txn, flow_type)
    db.session.commit()

    return jsonify({'transaction': txn.to_dict()}), 200


@bank_bp.route('/providers', methods=['GET'])
@jwt_required()
def list_providers():
    """How this customer can get their transactions in, best option first.

    Country-aware: someone in India is told plainly that direct connection is
    not available yet rather than being shown a bank picker that cannot find
    their bank.
    """
    country = (request.args.get('country') or 'US').upper()
    options = providers_for_country(country)
    return jsonify({
        'country': country,
        'providers': [
            {
                'id': p.id,
                'name': p.display_name,
                'supports_sync': p.supports_incremental_sync,
                'worldwide': not p.countries,
            }
            for p in options
        ],
    }), 200


@bank_bp.route('/statements', methods=['POST'])
@jwt_required()
def import_statement():
    """Import a bank statement file.

    The floor tier: works for any bank in any country, including every
    institution no aggregator has integrated. Reuses the same normalisation,
    classification and matching as a live connection, so an uploaded
    transaction is indistinguishable from a synced one downstream.
    """
    user = _current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401

    # Free on every plan, deliberately, and the reason is not generosity.
    #
    # Getting data in is the front door -- the same argument that made
    # scanning free. A half-empty account cannot tell anyone what they might
    # deduct, so gating the import gates the very thing that would make
    # someone subscribe.
    #
    # It is also the only route in for anyone whose country no aggregator
    # reaches. Charging for it would mean Zeno is unusable in most of the
    # world until you pay to find out whether it works.
    #
    # Bank sync stays paid because a live Plaid connection is a real
    # per-account monthly cost to us. A file upload costs nothing ongoing, so
    # the gate tracks actual cost rather than arbitrary value capture.

    upload = request.files.get('file')
    if not upload:
        return jsonify({'error': 'No file provided'}), 400

    provider = get_provider('file')
    label = (request.form.get('institution_name') or '').strip() or 'Uploaded statements'

    connection = BankConnection.query.filter_by(
        user_id=user.id, provider='file', institution_name=label
    ).first()
    if connection is None:
        result = provider.complete_connection({'institution_name': label})
        connection = BankConnection(
            user_id=user.id,
            provider=provider.id,
            external_item_id=f'{result.external_item_id}:{user.id}',
            access_token_encrypted=encrypt_token(''),
            institution_name=result.institution_name,
        )
        db.session.add(connection)
        db.session.commit()

    # What the business told us settles what the file cannot: the currency
    # its amounts are in, and which way round its dates are written.
    from models import BusinessProfile

    profile = BusinessProfile.query.filter_by(user_id=user.id).first()
    currency = (request.form.get('currency') or getattr(profile, 'primary_currency', None) or 'USD')[:3].upper()
    country = getattr(profile, 'country', None)
    day_first = (country != 'US') if country else None

    try:
        sync_result, parsed = provider.import_statement(
            upload.read(),
            date_format=request.form.get('date_format'),
            source_id=str(connection.id),
            currency=currency,
            day_first=day_first,
        )
    except BankProviderError as e:
        # The parser's messages are written for the customer -- they say what
        # to do next, not what went wrong internally.
        return jsonify({
            'error': 'Could not read that statement',
            'message': str(e),
            'code': 'STATEMENT_UNREADABLE',
        }), 400

    imported = 0
    for txn in sync_result.added:
        if BankTransaction.query.filter_by(external_transaction_id=txn.external_id).first():
            continue
        db.session.add(BankTransaction(
            user_id=user.id,
            connection_id=connection.id,
            provider=provider.id,
            **txn.as_row(),
        ))
        imported += 1

    connection.last_synced_at = datetime.utcnow()
    connection.status = 'active'
    db.session.commit()

    classify_user_transactions(user.id)
    match_user_transactions(user.id)
    from utils.invoices import match_deposits

    match_deposits(user.id)

    return jsonify({
        'imported': imported,
        'duplicates_skipped': len(sync_result.added) - imported,
        'rows_skipped': parsed.skipped_rows,
        # Every assumption the parser made, so the customer can catch a
        # misread before it reaches their tax estimate.
        'assumptions': parsed.assumptions,
        'connection': connection.to_dict() if hasattr(connection, 'to_dict') else None,
    }), 201
