"""Invoices and the people they go to.

Signed in:
    GET/POST      /api/invoices/customers            who the business invoices
    PUT/DELETE    /api/invoices/customers/<id>
    GET           /api/invoices                      list (?status=draft|issued|paid|void|open)
    POST          /api/invoices                      a draft
    GET/PUT/DELETE /api/invoices/<id>                one invoice (delete: drafts only)
    POST          /api/invoices/<id>/issue           number it and freeze it; returns the link once
    POST          /api/invoices/<id>/void
    POST          /api/invoices/<id>/payments        money received, by hand
    DELETE        /api/invoices/<id>/payments/<pid>
    GET           /api/invoices/<id>/pdf
    GET           /api/invoices/receivables          who owes what
    GET           /api/invoices/gst?year=&month=     GST on sales for a month, with input credit
    GET           /api/invoices/deposits/<txn>/candidates
    POST          /api/invoices/deposits/<txn>/match {invoice_id | "none"}

The client's side (no sign-in; token in the X-Invoice-Token header):
    GET           /api/shared/invoice
    GET           /api/shared/invoice.pdf

Free on every plan: an invoice is income data coming in, the same argument
as the statement upload. Rules in utils/invoices.
"""

import uuid
from datetime import date
from io import BytesIO

from flask import Blueprint, jsonify, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required
from utils.team import current_business_id

from models import db, BankTransaction, BusinessProfile, Customer, Invoice, InvoicePayment, User
from utils.invoices import (
    GST_RATES, IN_STATES, InvoiceError, InvoiceGone, candidates_for_transaction, create_invoice,
    delete_customer, delete_draft, dismiss_match, find_invoice, gst_output, invoice_view, issue_invoice,
    list_view, match_transaction, public_view, receivables, record_payment, remove_payment, save_customer,
    seller_view, share_link, update_invoice, void_invoice,
)

invoices_bp = Blueprint('invoices', __name__)
shared_invoice_bp = Blueprint('shared_invoice', __name__)

TOKEN_HEADER = 'X-Invoice-Token'


def _caller():
    try:
        return db.session.get(User, uuid.UUID(str(current_business_id())))
    except (ValueError, TypeError):
        return None


def _uuid(value):
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        return None


def _error(exc, status=400):
    return jsonify({'error': 'Check the invoice', 'message': str(exc), 'code': 'INVALID_INVOICE'}), status


def _own_invoice(user, invoice_id):
    key = _uuid(invoice_id)
    invoice = db.session.get(Invoice, key) if key else None
    return invoice if invoice is not None and invoice.user_id == user.id else None


def _profile(user):
    return BusinessProfile.query.filter_by(user_id=user.id).first()


def _private(response, status=None):
    if status is not None:
        response.status_code = status
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Robots-Tag'] = 'noindex'
    return response


# --------------------------------------------------------------------------
# Customers
# --------------------------------------------------------------------------

@invoices_bp.route('/customers', methods=['GET'])
@jwt_required()
def list_customers():
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    rows = Customer.query.filter_by(user_id=user.id).order_by(Customer.name.asc()).all()
    return jsonify({'customers': [c.to_dict() for c in rows]}), 200


@invoices_bp.route('/customers', methods=['POST'])
@jwt_required()
def add_customer():
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    try:
        customer = save_customer(user, request.get_json(silent=True) or {})
    except InvoiceError as exc:
        return _error(exc)
    return jsonify({'customer': customer.to_dict()}), 201


@invoices_bp.route('/customers/<customer_id>', methods=['PUT', 'DELETE'])
@jwt_required()
def change_customer(customer_id):
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    key = _uuid(customer_id)
    customer = db.session.get(Customer, key) if key else None
    if customer is None or customer.user_id != user.id:
        return jsonify({'error': 'Not found'}), 404
    try:
        if request.method == 'DELETE':
            delete_customer(customer)
            return jsonify({'deleted': True}), 200
        save_customer(user, request.get_json(silent=True) or {}, customer=customer)
    except InvoiceError as exc:
        return _error(exc)
    return jsonify({'customer': customer.to_dict()}), 200


# --------------------------------------------------------------------------
# Invoices
# --------------------------------------------------------------------------

@invoices_bp.route('', methods=['GET'])
@invoices_bp.route('/', methods=['GET'])
@jwt_required()
def list_invoices():
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    status = (request.args.get('status') or '').strip()
    query = Invoice.query.filter_by(user_id=user.id)
    if status == 'open':
        query = query.filter(Invoice.status == Invoice.STATUS_ISSUED)
    elif status in (Invoice.STATUS_DRAFT, Invoice.STATUS_ISSUED, Invoice.STATUS_PAID, Invoice.STATUS_VOID):
        query = query.filter(Invoice.status == status)
    rows = query.order_by(Invoice.issue_date.desc(), Invoice.created_at.desc()).limit(500).all()
    profile = _profile(user)
    return jsonify({
        'invoices': [list_view(i) for i in rows],
        'receivables': receivables(user.id),
        'seller': seller_view(profile, user),
        'currency': getattr(profile, 'primary_currency', None) or 'USD',
        'gst_applies': bool(getattr(profile, 'tax_registration', None)) and getattr(profile, 'country', None) == 'IN',
        'gst_rates': [float(r) for r in GST_RATES],
        'states': [{'code': k, 'name': v} for k, v in IN_STATES.items()],
    }), 200


@invoices_bp.route('', methods=['POST'])
@invoices_bp.route('/', methods=['POST'])
@jwt_required()
def add_invoice():
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    try:
        invoice = create_invoice(user, request.get_json(silent=True) or {})
    except InvoiceError as exc:
        return _error(exc)
    return jsonify({'invoice': invoice_view(invoice, _profile(user), user)}), 201


@invoices_bp.route('/receivables', methods=['GET'])
@jwt_required()
def get_receivables():
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    rows = Invoice.query.filter_by(user_id=user.id, status=Invoice.STATUS_ISSUED).order_by(Invoice.due_date.asc()).all()
    return jsonify({**receivables(user.id), 'invoices': [list_view(i) for i in rows if i.outstanding > 0]}), 200


@invoices_bp.route('/gst', methods=['GET'])
@jwt_required()
def gst_month():
    """What a GSTR-3B for the month would carry: tax on sales, credit on purchases."""
    from utils.close import month_bounds
    from utils.tax import gst_input_credit

    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    today = date.today()
    try:
        year = int(request.args.get('year') or today.year)
        month = int(request.args.get('month') or today.month)
        start, end = month_bounds(year, month)
    except (ValueError, TypeError):
        return jsonify({'error': 'year and month are required'}), 400
    output = gst_output(user.id, start, end)
    credit = gst_input_credit(user.id, start, end)
    return jsonify({
        'year': year, 'month': month, 'start': start.isoformat(), 'end': end.isoformat(),
        'sales': output, 'purchases': credit,
        'net_payable': round(max(output['output_tax'] - credit['input_credit'], 0.0), 2),
        'credit_carried': round(max(credit['input_credit'] - output['output_tax'], 0.0), 2),
    }), 200


@invoices_bp.route('/<invoice_id>', methods=['GET', 'PUT', 'DELETE'])
@jwt_required()
def one_invoice(invoice_id):
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    invoice = _own_invoice(user, invoice_id)
    if invoice is None:
        return jsonify({'error': 'Not found'}), 404
    try:
        if request.method == 'PUT':
            update_invoice(invoice, request.get_json(silent=True) or {})
        elif request.method == 'DELETE':
            delete_draft(invoice)
            return jsonify({'deleted': True}), 200
    except InvoiceError as exc:
        return _error(exc)
    return jsonify({'invoice': invoice_view(invoice, _profile(user), user)}), 200


@invoices_bp.route('/<invoice_id>/issue', methods=['POST'])
@jwt_required()
def issue(invoice_id):
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    invoice = _own_invoice(user, invoice_id)
    if invoice is None:
        return jsonify({'error': 'Not found'}), 404
    try:
        token = issue_invoice(invoice)
    except InvoiceError as exc:
        return _error(exc)
    # The only response that ever carries the link. It is not stored.
    return _private(jsonify({'invoice': invoice_view(invoice, _profile(user), user), 'link': share_link(token)}), 200)


@invoices_bp.route('/<invoice_id>/void', methods=['POST'])
@jwt_required()
def void(invoice_id):
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    invoice = _own_invoice(user, invoice_id)
    if invoice is None:
        return jsonify({'error': 'Not found'}), 404
    try:
        void_invoice(invoice, (request.get_json(silent=True) or {}).get('reason'))
    except InvoiceError as exc:
        return _error(exc)
    return jsonify({'invoice': invoice_view(invoice, _profile(user), user)}), 200


@invoices_bp.route('/<invoice_id>/payments', methods=['POST'])
@jwt_required()
def add_payment(invoice_id):
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    invoice = _own_invoice(user, invoice_id)
    if invoice is None:
        return jsonify({'error': 'Not found'}), 404
    data = request.get_json(silent=True) or {}
    try:
        record_payment(invoice, data.get('amount'), data.get('paid_on') or date.today(), InvoicePayment.SOURCE_MANUAL,
                       tds_withheld=data.get('tds_withheld') or 0, note=data.get('note'), confidence=1.0,
                       actor_id=user.id)
    except InvoiceError as exc:
        return _error(exc)
    return jsonify({'invoice': invoice_view(invoice, _profile(user), user)}), 201


@invoices_bp.route('/<invoice_id>/payments/<payment_id>', methods=['DELETE'])
@jwt_required()
def delete_payment(invoice_id, payment_id):
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    invoice = _own_invoice(user, invoice_id)
    key = _uuid(payment_id)
    payment = db.session.get(InvoicePayment, key) if key else None
    if invoice is None or payment is None or payment.invoice_id != invoice.id:
        return jsonify({'error': 'Not found'}), 404
    remove_payment(payment)
    return jsonify({'invoice': invoice_view(invoice, _profile(user), user)}), 200


@invoices_bp.route('/<invoice_id>/pdf', methods=['GET'])
@jwt_required()
def pdf(invoice_id):
    from utils.invoice_pdf import render_invoice_pdf

    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    invoice = _own_invoice(user, invoice_id)
    if invoice is None:
        return jsonify({'error': 'Not found'}), 404
    data = render_invoice_pdf(invoice_view(invoice, _profile(user), user))
    name = f'{(invoice.number or "draft").replace("/", "-")}.pdf'
    return send_file(BytesIO(data), mimetype='application/pdf', as_attachment=True, download_name=name)


# --------------------------------------------------------------------------
# Deposits
# --------------------------------------------------------------------------

def _own_deposit(user, transaction_id):
    key = _uuid(transaction_id)
    txn = db.session.get(BankTransaction, key) if key else None
    return txn if txn is not None and txn.user_id == user.id else None


@invoices_bp.route('/deposits/<transaction_id>/candidates', methods=['GET'])
@jwt_required()
def deposit_candidates_route(transaction_id):
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    txn = _own_deposit(user, transaction_id)
    if txn is None:
        return jsonify({'error': 'Not found'}), 404
    found = [{k: v for k, v in c.items() if k != 'invoice'} for c in candidates_for_transaction(txn)]
    return jsonify({'transaction': txn.to_dict(), 'candidates': found}), 200


@invoices_bp.route('/deposits/<transaction_id>/match', methods=['POST'])
@jwt_required()
def match_deposit(transaction_id):
    user = _caller()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    txn = _own_deposit(user, transaction_id)
    if txn is None:
        return jsonify({'error': 'Not found'}), 404
    data = request.get_json(silent=True) or {}
    invoice_id = data.get('invoice_id')
    try:
        if invoice_id in (None, '', 'none'):
            dismiss_match(txn)
            return jsonify({'transaction': txn.to_dict(), 'invoice': None}), 200
        invoice = _own_invoice(user, invoice_id)
        if invoice is None:
            return jsonify({'error': 'Not found'}), 404
        match_transaction(txn, invoice, user.id, tds_withheld=data.get('tds_withheld'))
    except InvoiceError as exc:
        return _error(exc)
    return jsonify({'transaction': txn.to_dict(), 'invoice': invoice_view(invoice, _profile(user), user)}), 200


# --------------------------------------------------------------------------
# The client's view
# --------------------------------------------------------------------------

def _shared():
    invoice = find_invoice(request.headers.get(TOKEN_HEADER, ''))
    if invoice is None:
        return None, _private(jsonify({'error': 'Not found'}), 404)
    user = db.session.get(User, invoice.user_id)
    profile = BusinessProfile.query.filter_by(user_id=invoice.user_id).first()
    try:
        view = public_view(invoice, profile, user)
    except InvoiceGone as exc:
        return None, _private(jsonify({'error': 'Gone', 'message': str(exc), 'code': 'INVOICE_GONE'}), 410)
    return (invoice, view), None


@shared_invoice_bp.route('/invoice', methods=['GET'])
def shared_invoice():
    found, err = _shared()
    if err is not None:
        return err
    _invoice, view = found
    return _private(jsonify({'invoice': view}), 200)


@shared_invoice_bp.route('/invoice.pdf', methods=['GET'])
def shared_invoice_pdf():
    from utils.invoice_pdf import render_invoice_pdf

    found, err = _shared()
    if err is not None:
        return err
    invoice, view = found
    data = render_invoice_pdf(view)
    name = f'{(invoice.number or "invoice").replace("/", "-")}.pdf'
    response = send_file(BytesIO(data), mimetype='application/pdf', as_attachment=True, download_name=name)
    return _private(response)
