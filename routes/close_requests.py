"""A month's request, answered from the link in a message. No sign-in.

The token is the whole authorisation, so it never travels in a URL path or
query string. The link carries it in the fragment (zeno.example.com/request#...),
which browsers do not send to any server, and the page sends it here in the
X-Request-Token header. That keeps it out of CDN logs, Cloud Run request logs,
analytics and Referer headers -- every place a URL is copied to.

Three more things follow from the token being the authorisation:

  * it opens one month of one business, and only the questions in it -- no
    receipt images, no other months, nothing about the account;
  * an unknown token and a token for someone else look identical (404), and
    an expired one says so without saying whose it was (410);
  * responses are marked no-store and no-referrer, so the link does not
    linger in caches or leak to anything the page loads.

There is no rate limit on guessing: tokens carry 256 bits of randomness, which
no request rate makes guessable. Uploads are bounded by the customer's fair-use
limit, the same as any other upload.
"""

from flask import Blueprint, current_app, jsonify, request as http

from models import db, CloseRequestItem, ClosePeriod, User
from utils.agents.asks import (
    RequestGone, answer_item, attach_evidence, find_request, request_view,
    stop_reminders, sync_request,
)
from utils.close import refresh_exceptions

close_requests_bp = Blueprint('close_requests', __name__)

TOKEN_HEADER = 'X-Request-Token'

UNSUPPORTED = (
    'Zeno reads photos and PDFs of receipts — JPEG, PNG, WebP, HEIC or PDF. '
    'Try a photo of the receipt instead.'
)


def _private(response, status=200):
    response.status_code = status
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Robots-Tag'] = 'noindex'
    return response


def _not_found():
    return _private(jsonify({
        'error': 'Not found',
        'message': 'This link does not work. Use the most recent message from Zeno, or sign in.',
    }), 404)


def current_view(close_request):
    """Refresh the month first, so the list reflects fixes made anywhere in Zeno."""
    period = close_request.period
    if period.status != ClosePeriod.STATUS_CLOSED:
        refresh_exceptions(period)
    sync_request(period)
    db.session.refresh(close_request)
    return request_view(close_request)


def receive_evidence(item, customer):
    """Shared by the link and the signed-in app: store a receipt for one charge."""
    from utils.plan_limits import check_fair_use
    from utils.storage import StorageError

    fair_use = check_fair_use(customer)
    if fair_use:
        return jsonify(fair_use), 429

    file = http.files.get('file')
    if file is None or not file.filename:
        return jsonify({'error': 'No file', 'message': 'Choose a photo or PDF of the receipt.'}), 400

    try:
        attach_evidence(item, file, customer.id)
    except StorageError as exc:
        if 'unsupported' in str(exc):
            return jsonify({'error': 'Unsupported file', 'message': UNSUPPORTED,
                            'code': 'UNSUPPORTED_FILE_TYPE'}), 400
        current_app.logger.error(f'request evidence: storage unavailable: {exc}')
        db.session.rollback()
        return jsonify({
            'error': 'Could not save your receipt',
            'message': 'Nothing was saved and nothing was lost. Please try again in a moment.',
            'code': 'STORAGE_UNAVAILABLE',
        }), 503
    return None


def _request_from_header():
    return find_request((http.headers.get(TOKEN_HEADER) or '').strip())


def _item(close_request, item_id):
    import uuid

    try:
        iid = uuid.UUID(str(item_id))
    except (ValueError, TypeError):
        return None
    return CloseRequestItem.query.filter_by(id=iid, request_id=close_request.id).first()


@close_requests_bp.route('/view', methods=['GET'])
def view():
    close_request = _request_from_header()
    if close_request is None:
        return _not_found()
    view_data = current_view(close_request)
    if close_request.status == close_request.STATUS_EXPIRED:
        raise RequestGone('This link has expired. Sign in to Zeno to see what is still needed.')
    return _private(jsonify(view_data))


@close_requests_bp.route('/items/<item_id>/answer', methods=['POST'])
def answer(item_id):
    close_request = _request_from_header()
    item = _item(close_request, item_id) if close_request else None
    if item is None:
        return _not_found()
    answer_item(item, http.get_json(silent=True) or {}, close_request.user_id)
    return _private(jsonify(current_view(close_request)))


@close_requests_bp.route('/items/<item_id>/evidence', methods=['POST'])
def evidence(item_id):
    close_request = _request_from_header()
    item = _item(close_request, item_id) if close_request else None
    if item is None:
        return _not_found()
    customer = db.session.get(User, close_request.user_id)
    refused = receive_evidence(item, customer)
    if refused:
        body, status = refused
        return _private(body, status)
    return _private(jsonify(current_view(close_request)), 201)


@close_requests_bp.route('/stop', methods=['POST'])
def stop():
    """Turn off reminders for this month. A POST, never a GET: mail scanners
    open every link in a message, and one of them must not be able to switch
    a customer's reminders off."""
    close_request = _request_from_header()
    if close_request is None:
        return _not_found()
    stop_reminders(close_request)
    return _private(jsonify(current_view(close_request)))
