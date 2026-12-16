import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation

from dateutil import parser as date_parser
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy import desc

from models import db, RiskEvent, RiskScore, RiskCase, RiskCaseFeedback
from utils.risk_scoring import score_transaction
from utils.risk_case_summary import generate_case_summary

risk_bp = Blueprint('risk', __name__)

ALLOWED_CHANNELS = {'card_present', 'card_not_present', 'wire', 'ach', 'crypto'}
ALLOWED_CASE_STATUSES = {'open', 'in_review', 'closed'}
ALLOWED_FEEDBACK_ACTIONS = {'true_positive', 'false_positive', 'escalate'}
CASE_OPENING_DECISIONS = {'review', 'block'}

MAX_PER_PAGE = 100
DEFAULT_PER_PAGE = 20


def _user_uuid():
    """Resolve and validate the current JWT identity as a UUID. Returns
    (uuid_or_none, error_response_or_none)."""
    user_id = get_jwt_identity()
    if user_id is None:
        return None, (jsonify({'error': 'Unauthorized', 'message': 'User identity not found'}), 401)
    try:
        return uuid.UUID(str(user_id)), None
    except (ValueError, AttributeError):
        return None, (jsonify({'error': 'Unauthorized', 'message': 'Invalid user identity in token'}), 401)


def _validate_event_payload(data):
    """Validate an incoming event dict. Returns (cleaned_dict_or_none, error_message_or_none)."""
    if not data:
        return None, 'Request body is required'

    if 'amount' not in data:
        return None, 'amount is required'
    try:
        amount = Decimal(str(data['amount']))
    except (InvalidOperation, ValueError, TypeError):
        return None, 'amount must be a valid number'
    if amount <= 0:
        return None, 'amount must be greater than 0'

    channel = data.get('channel')
    if not channel or channel not in ALLOWED_CHANNELS:
        return None, f'channel must be one of: {", ".join(sorted(ALLOWED_CHANNELS))}'

    country = data.get('country')
    if country is not None and len(str(country)) != 2:
        return None, 'country must be a 2-letter ISO country code'

    occurred_at_raw = data.get('occurred_at')
    if not occurred_at_raw:
        return None, 'occurred_at is required'
    try:
        occurred_at = date_parser.isoparse(occurred_at_raw)
        if occurred_at.tzinfo is not None:
            occurred_at = occurred_at.replace(tzinfo=None)
    except (ValueError, TypeError):
        return None, 'occurred_at must be a valid ISO-8601 timestamp'

    return {
        'external_event_id': data.get('external_event_id'),
        'customer_id': data.get('customer_id'),
        'account_id': data.get('account_id'),
        'amount': amount,
        'currency': (data.get('currency') or 'USD').upper(),
        'merchant_category': data.get('merchant_category'),
        'country': country.upper() if country else None,
        'channel': channel,
        'device_id': data.get('device_id'),
        'ip_address': data.get('ip_address'),
        'originator_name': data.get('originator_name'),
        'beneficiary_name': data.get('beneficiary_name'),
        'narrative': data.get('narrative'),
        'occurred_at': occurred_at,
    }, None


def _ingest_and_score_event(user_uuid, cleaned):
    """Create (or reuse, if external_event_id already exists) a RiskEvent,
    score it, and open a case if the decision warrants review.
    Returns (event, score, case_or_none, created_bool)."""
    existing = None
    if cleaned['external_event_id']:
        existing = RiskEvent.query.filter_by(
            user_id=user_uuid,
            external_event_id=cleaned['external_event_id']
        ).first()

    if existing:
        score = existing.scores.order_by(desc(RiskScore.created_at)).first()
        case = existing.cases.first()
        return existing, score, case, False

    event = RiskEvent(user_id=user_uuid, **cleaned)
    db.session.add(event)
    db.session.flush()  # assign event.id without committing yet

    result = score_transaction(event)
    score = RiskScore(
        event_id=event.id,
        user_id=user_uuid,
        fraud_score=result['fraud_score'],
        aml_score=result['aml_score'],
        unified_score=result['unified_score'],
        decision=result['decision'],
        signals=result['signals'],
        scoring_version=result['scoring_version'],
    )
    db.session.add(score)
    db.session.flush()

    case = None
    if result['decision'] in CASE_OPENING_DECISIONS:
        case = RiskCase(
            user_id=user_uuid,
            event_id=event.id,
            score_id=score.id,
            customer_id=event.customer_id,
            status='open',
        )
        db.session.add(case)

    db.session.commit()
    return event, score, case, True


@risk_bp.route('/events', methods=['POST'])
@jwt_required()
def create_event():
    """
    Ingest and score a single transaction event.

    Response: {"event": {...}, "score": {...}, "case": {...} | null}
    """
    try:
        user_uuid, err = _user_uuid()
        if err:
            return err

        data = request.get_json()
        cleaned, error = _validate_event_payload(data)
        if error:
            return jsonify({'error': error}), 400

        event, score, case, created = _ingest_and_score_event(user_uuid, cleaned)

        return jsonify({
            'event': event.to_dict(),
            'score': score.to_dict() if score else None,
            'case': case.to_dict() if case else None,
        }), 201 if created else 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500


@risk_bp.route('/events/batch', methods=['POST'])
@jwt_required()
def create_events_batch():
    """
    Ingest and score a batch of transaction events.

    Request body: {"events": [{...}, {...}]}
    Response: {"ingested": <count>, "results": [{"event": {...}, "score": {...},
               "case": {...} | null} | {"error": "..."}]}
    """
    try:
        user_uuid, err = _user_uuid()
        if err:
            return err

        data = request.get_json()
        if not data or not isinstance(data.get('events'), list):
            return jsonify({'error': 'Request body must include an "events" list'}), 400
        if len(data['events']) == 0:
            return jsonify({'error': 'events list cannot be empty'}), 400
        if len(data['events']) > 500:
            return jsonify({'error': 'Cannot ingest more than 500 events per batch'}), 400

        results = []
        ingested = 0
        for raw_event in data['events']:
            cleaned, error = _validate_event_payload(raw_event)
            if error:
                results.append({'error': error, 'external_event_id': (raw_event or {}).get('external_event_id')})
                continue

            event, score, case, _created = _ingest_and_score_event(user_uuid, cleaned)
            ingested += 1
            results.append({
                'event': event.to_dict(),
                'score': score.to_dict() if score else None,
                'case': case.to_dict() if case else None,
            })

        return jsonify({'ingested': ingested, 'results': results}), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500


@risk_bp.route('/events', methods=['GET'])
@jwt_required()
def list_events():
    """
    List risk events for the current user, optionally filtered by decision.

    Query params: decision=allow|review|block, page, per_page
    """
    try:
        user_uuid, err = _user_uuid()
        if err:
            return err

        decision = request.args.get('decision')
        if decision and decision not in {'allow', 'review', 'block'}:
            return jsonify({'error': 'decision must be one of: allow, review, block'}), 400

        page = max(1, request.args.get('page', 1, type=int))
        per_page = min(MAX_PER_PAGE, max(1, request.args.get('per_page', DEFAULT_PER_PAGE, type=int)))

        query = RiskEvent.query.filter_by(user_id=user_uuid)
        if decision:
            query = query.join(RiskScore, RiskScore.event_id == RiskEvent.id).filter(RiskScore.decision == decision)

        query = query.order_by(desc(RiskEvent.occurred_at))
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)

        events = []
        for event in pagination.items:
            latest_score = event.scores.order_by(desc(RiskScore.created_at)).first()
            event_dict = event.to_dict()
            event_dict['score'] = latest_score.to_dict() if latest_score else None
            events.append(event_dict)

        return jsonify({
            'events': events,
            'page': page,
            'per_page': per_page,
            'total': pagination.total,
            'total_pages': pagination.pages,
        }), 200

    except Exception as e:
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500


@risk_bp.route('/events/<event_id>', methods=['GET'])
@jwt_required()
def get_event(event_id):
    """Get a single risk event with its score(s)."""
    try:
        user_uuid, err = _user_uuid()
        if err:
            return err

        event = RiskEvent.query.filter_by(id=event_id, user_id=user_uuid).first()
        if not event:
            return jsonify({'error': 'Event not found'}), 404

        event_dict = event.to_dict()
        event_dict['scores'] = [s.to_dict() for s in event.scores.order_by(desc(RiskScore.created_at)).all()]
        return jsonify(event_dict), 200

    except Exception as e:
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500


@risk_bp.route('/cases', methods=['GET'])
@jwt_required()
def list_cases():
    """
    List investigation cases for the current user.

    Query params: status=open|in_review|closed, page, per_page
    """
    try:
        user_uuid, err = _user_uuid()
        if err:
            return err

        status = request.args.get('status')
        if status and status not in ALLOWED_CASE_STATUSES:
            return jsonify({'error': f'status must be one of: {", ".join(sorted(ALLOWED_CASE_STATUSES))}'}), 400

        page = max(1, request.args.get('page', 1, type=int))
        per_page = min(MAX_PER_PAGE, max(1, request.args.get('per_page', DEFAULT_PER_PAGE, type=int)))

        query = RiskCase.query.filter_by(user_id=user_uuid)
        if status:
            query = query.filter_by(status=status)

        query = query.order_by(desc(RiskCase.created_at))
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)

        return jsonify({
            'cases': [c.to_dict(include_event_score=True) for c in pagination.items],
            'page': page,
            'per_page': per_page,
            'total': pagination.total,
            'total_pages': pagination.pages,
        }), 200

    except Exception as e:
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500


@risk_bp.route('/cases/<case_id>', methods=['GET'])
@jwt_required()
def get_case(case_id):
    """Get a single case with its event, score, and feedback history."""
    try:
        user_uuid, err = _user_uuid()
        if err:
            return err

        case = RiskCase.query.filter_by(id=case_id, user_id=user_uuid).first()
        if not case:
            return jsonify({'error': 'Case not found'}), 404

        case_dict = case.to_dict(include_event_score=True)
        case_dict['feedback'] = [f.to_dict() for f in case.feedback.order_by(desc(RiskCaseFeedback.created_at)).all()]
        return jsonify(case_dict), 200

    except Exception as e:
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500


@risk_bp.route('/cases/<case_id>', methods=['PATCH'])
@jwt_required()
def update_case(case_id):
    """
    Update a case's status.

    Request body: {"status": "open" | "in_review" | "closed"}
    """
    try:
        user_uuid, err = _user_uuid()
        if err:
            return err

        case = RiskCase.query.filter_by(id=case_id, user_id=user_uuid).first()
        if not case:
            return jsonify({'error': 'Case not found'}), 404

        data = request.get_json()
        if not data or 'status' not in data:
            return jsonify({'error': 'status is required'}), 400
        if data['status'] not in ALLOWED_CASE_STATUSES:
            return jsonify({'error': f'status must be one of: {", ".join(sorted(ALLOWED_CASE_STATUSES))}'}), 400

        case.status = data['status']
        case.closed_at = datetime.utcnow() if data['status'] == 'closed' else None
        db.session.commit()

        return jsonify({'message': 'Case updated successfully', 'case': case.to_dict()}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500


@risk_bp.route('/cases/<case_id>/summary', methods=['POST'])
@jwt_required()
def generate_summary(case_id):
    """Generate (or regenerate) the AI summary for a case."""
    try:
        user_uuid, err = _user_uuid()
        if err:
            return err

        case = RiskCase.query.filter_by(id=case_id, user_id=user_uuid).first()
        if not case:
            return jsonify({'error': 'Case not found'}), 404

        event = db.session.get(RiskEvent, case.event_id)
        score = db.session.get(RiskScore, case.score_id)

        case.ai_summary = generate_case_summary(event, score)
        db.session.commit()

        return jsonify({'case': case.to_dict()}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500


@risk_bp.route('/cases/<case_id>/feedback', methods=['POST'])
@jwt_required()
def submit_feedback(case_id):
    """
    Submit analyst feedback on a case.

    Request body: {"action": "true_positive" | "false_positive" | "escalate", "notes": "..."}
    """
    try:
        user_uuid, err = _user_uuid()
        if err:
            return err

        case = RiskCase.query.filter_by(id=case_id, user_id=user_uuid).first()
        if not case:
            return jsonify({'error': 'Case not found'}), 404

        data = request.get_json()
        if not data or 'action' not in data:
            return jsonify({'error': 'action is required'}), 400
        if data['action'] not in ALLOWED_FEEDBACK_ACTIONS:
            return jsonify({'error': f'action must be one of: {", ".join(sorted(ALLOWED_FEEDBACK_ACTIONS))}'}), 400

        feedback = RiskCaseFeedback(
            case_id=case.id,
            user_id=user_uuid,
            action=data['action'],
            notes=data.get('notes'),
        )
        db.session.add(feedback)

        if data['action'] == 'escalate':
            case.status = 'in_review'

        db.session.commit()

        return jsonify({'message': 'Feedback recorded successfully', 'feedback': feedback.to_dict()}), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Internal Server Error', 'message': str(e)}), 500
