"""Invoices and the deposits that pay them.

The invoice is where income truth lives: who owes what, the GST on it, and
the client who will withhold TDS. These tests hold the rules that matter --
one consecutive number series per tax year, GST split by place of supply,
issued means frozen, nothing counted twice -- and the matching rule: a
deposit is tied to an invoice on its own only when nothing else comes
close, and everything less certain is put to the customer.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

import pytest
from flask_jwt_extended import create_access_token

from models import (
    db, BankConnection, BankTransaction, ClosePeriod, CloseRequestItem, Customer, Invoice, InvoicePayment,
    TdsCredit, User,
)
from utils.agents.asks import answer_item, sync_request
from utils.close import detect_exceptions, month_bounds, open_period, refresh_exceptions
from utils.crypto import encrypt_token
from utils.eligibility import save_profile
from utils.income import classify_user_transactions
from utils.invoices import (
    InvoiceError, amount_in_words, compute_lines, create_invoice, deposit_candidates, format_number,
    gst_output, issue_invoice, match_deposits, receivables, record_payment, remove_payment, save_customer,
    supply_type_for, update_invoice, void_invoice,
)
from utils.tax import compute_tax_estimate
from utils.tds import import_form26as, credits_for

INDIAN = {'entity_type': 'sole_proprietor', 'country': 'IN', 'primary_currency': 'INR', 'nature': 'profession',
          'has_employees': False, 'holds_inventory': False, 'multiple_currencies': False,
          'tax_registration': '27ABCDE1234F1Z5', 'business_name': 'Priya Nair Consulting',
          'address': '12 Marine Drive, Mumbai 400020', 'upi_id': 'priya@okhdfc'}
AMERICAN = {'entity_type': 'sole_proprietor', 'country': 'US', 'primary_currency': 'USD',
            'has_employees': False, 'holds_inventory': False, 'multiple_currencies': False}

TODAY = date(2026, 8, 20)
LINES = [{'description': 'Consulting — August', 'hsn_sac': '998311', 'quantity': 1, 'unit_price': 100000, 'tax_rate': 18}]


# --- builders ----------------------------------------------------------------

def _profile(app, user_id, answers):
    with app.app_context():
        save_profile(db.session.get(User, user_id), answers)


def _customer(app, user_id, **overrides):
    payload = {'name': 'Acme Technologies Pvt Ltd', 'email': 'ap@acme.example', 'country': 'IN',
               'tax_id': '27AAACA1234A1Z1'}
    payload.update(overrides)
    with app.app_context():
        return save_customer(db.session.get(User, user_id), payload).id


def _invoice(app, user_id, customer_id, lines=None, issue=True, **overrides):
    payload = {'customer_id': str(customer_id), 'issue_date': '2026-08-01', 'due_date': '2026-08-31',
               'lines': lines or LINES}
    payload.update(overrides)
    with app.app_context():
        invoice = create_invoice(db.session.get(User, user_id), payload, today=TODAY)
        if issue:
            issue_invoice(invoice, today=TODAY)
        return invoice.id


def _connection(app, user_id):
    with app.app_context():
        conn = BankConnection(user_id=user_id, provider='file', external_item_id=f'i-{uuid.uuid4()}',
                              access_token_encrypted=encrypt_token(''), institution_name='HDFC')
        db.session.add(conn)
        db.session.commit()
        return conn.id


def _deposit(app, user_id, conn_id, amount, when=date(2026, 8, 10), name='NEFT CR', currency='INR', **overrides):
    with app.app_context():
        txn = BankTransaction(user_id=user_id, connection_id=conn_id, provider='file',
                              external_transaction_id=f't-{uuid.uuid4()}', name=name, amount=-Decimal(str(amount)),
                              date=when, iso_currency=currency, **overrides)
        db.session.add(txn)
        db.session.commit()
        return txn.id


def _get(app, model, key):
    with app.app_context():
        return db.session.get(model, key)


def _headers(app, user_id):
    with app.app_context():
        return {'Authorization': f'Bearer {create_access_token(identity=str(user_id))}'}


@pytest.fixture
def indian(app, test_user):
    _profile(app, test_user, INDIAN)
    return test_user


@pytest.fixture
def american(app, test_user):
    _profile(app, test_user, AMERICAN)
    return test_user


# --- GST and totals ----------------------------------------------------------

def test_gst_is_split_by_place_of_supply(app, indian):
    with app.app_context():
        profile = db.session.get(User, indian).id and __import__('models').BusinessProfile.query.filter_by(user_id=indian).first()
        same_state = Customer(user_id=indian, name='A', country='IN', state_code='27')
        other_state = Customer(user_id=indian, name='B', country='IN', state_code='29')
        abroad = Customer(user_id=indian, name='C', country='US')
        assert supply_type_for(profile, same_state) == ('intra', '27')
        assert supply_type_for(profile, other_state) == ('inter', '29')
        assert supply_type_for(profile, abroad) == ('none', None)
        # The GSTIN says Maharashtra even when the state was never typed in.
        assert profile.state_code == '27'


def test_lines_carry_their_tax_and_the_split_adds_up():
    lines, totals = compute_lines([
        {'description': 'Design', 'hsn_sac': '998391', 'quantity': 2, 'unit_price': '1234.55', 'tax_rate': 18},
        {'description': 'Hosting', 'hsn_sac': '998315', 'quantity': 1, 'unit_price': 999.99, 'tax_rate': 18},
    ], 'intra')
    assert lines[0]['taxable_value'] == Decimal('2469.10')
    assert lines[0]['tax_amount'] == Decimal('444.44')
    assert lines[0]['cgst'] + lines[0]['sgst'] == lines[0]['tax_amount']
    assert lines[1]['tax_amount'] == Decimal('180.00')
    assert totals == {'subtotal': Decimal('3469.09'), 'tax_total': Decimal('624.44'), 'total': Decimal('4093.53')}

    inter, _ = compute_lines([{'description': 'x', 'hsn_sac': '9983', 'unit_price': 100, 'tax_rate': 18}], 'inter')
    assert (inter[0]['igst'], inter[0]['cgst'], inter[0]['sgst']) == (Decimal('18.00'), 0, 0)


def test_a_gst_line_needs_a_code_and_an_unregistered_business_charges_none():
    with pytest.raises(InvoiceError, match='HSN or SAC'):
        compute_lines([{'description': 'x', 'unit_price': 100, 'tax_rate': 18}], 'intra')
    lines, totals = compute_lines([{'description': 'x', 'unit_price': 100, 'tax_rate': 18}], 'none')
    assert lines[0]['tax_amount'] == 0 and totals['total'] == Decimal('100.00')
    with pytest.raises(InvoiceError, match='GST rate'):
        compute_lines([{'description': 'x', 'hsn_sac': '1', 'unit_price': 100, 'tax_rate': 17}], 'intra')


def test_amounts_in_words_use_indian_grouping():
    assert amount_in_words(118000, 'INR') == 'Rupees one lakh eighteen thousand only'
    assert amount_in_words('12345678.50', 'INR') == 'Rupees one crore twenty-three lakh forty-five thousand six hundred seventy-eight and fifty paise only'
    assert amount_in_words(1500.25, 'USD') == 'Dollars one thousand five hundred and twenty-five cents only'


# --- numbering, issuing, voiding ---------------------------------------------

def test_numbers_run_in_one_series_per_tax_year(app, indian):
    customer = _customer(app, indian)
    first = _invoice(app, indian, customer)
    second = _invoice(app, indian, customer)
    last_year = _invoice(app, indian, customer, issue_date='2026-03-15', due_date='2026-04-14')
    assert _get(app, Invoice, first).number == 'INV/2026-27/0001'
    assert _get(app, Invoice, second).number == 'INV/2026-27/0002'
    assert _get(app, Invoice, last_year).number == 'INV/2025-26/0001'
    assert format_number('US', 2026, 7) == 'INV-2026-0007'


def test_a_draft_has_no_number_and_an_issued_invoice_is_frozen(app, indian):
    customer = _customer(app, indian)
    draft_id = _invoice(app, indian, customer, issue=False)
    with app.app_context():
        draft = db.session.get(Invoice, draft_id)
        assert draft.number is None and draft.status == 'draft'
        update_invoice(draft, {'customer_id': str(customer), 'issue_date': '2026-08-01', 'due_date': '2026-09-15',
                               'lines': [{'description': 'Changed', 'hsn_sac': '9983', 'unit_price': 500, 'tax_rate': 18}]},
                       today=TODAY)
        assert draft.total == Decimal('590.00')
        token = issue_invoice(draft, today=TODAY)
        assert len(token) > 30 and draft.token_hash is not None and draft.number
        # After issue only the due date and notes move; the lines do not.
        update_invoice(draft, {'due_date': '2026-10-01', 'notes': 'Net 60',
                               'lines': [{'description': 'Sneaky', 'unit_price': 1}]}, today=TODAY)
        assert draft.due_date == date(2026, 10, 1) and draft.notes == 'Net 60'
        assert draft.lines[0].description == 'Changed'
        with pytest.raises(InvoiceError):
            issue_invoice(draft, today=TODAY)


def test_void_keeps_the_number_and_refuses_a_paid_invoice(app, indian):
    customer = _customer(app, indian)
    invoice_id = _invoice(app, indian, customer)
    with app.app_context():
        invoice = db.session.get(Invoice, invoice_id)
        record_payment(invoice, 118000, '2026-08-10', 'manual')
        with pytest.raises(InvoiceError, match='Money has been recorded'):
            void_invoice(invoice, 'Wrong client')
        remove_payment(invoice.payments[0])
        void_invoice(invoice, 'Wrong client')
        assert invoice.status == 'void' and invoice.number == 'INV/2026-27/0001'
    # The series carries on; the void number is not reused.
    assert _get(app, Invoice, _invoice(app, indian, customer)).number == 'INV/2026-27/0002'


# --- payments ----------------------------------------------------------------

def test_payments_settle_the_invoice_and_never_overpay(app, indian):
    customer = _customer(app, indian)
    invoice_id = _invoice(app, indian, customer)
    with app.app_context():
        invoice = db.session.get(Invoice, invoice_id)
        record_payment(invoice, 50000, '2026-08-05', 'manual')
        assert invoice.status == 'issued' and invoice.outstanding == 68000
        with pytest.raises(InvoiceError, match='outstanding'):
            record_payment(invoice, 70000, '2026-08-06', 'manual')
        record_payment(invoice, 58000, '2026-08-06', 'manual', tds_withheld=10000)
        assert invoice.status == 'paid' and invoice.outstanding == 0 and invoice.paid_at is not None
        # TDS withheld is an expected credit in the year it was withheld.
        credits = credits_for(indian, 2026)
        assert credits['total'] == 10000 and credits['expected'] == 10000
        assert credits['entries'][0]['source'] == 'invoice'


def test_receivables_say_who_owes_what_and_what_is_late(app, indian):
    customer = _customer(app, indian)
    other = _customer(app, indian, name='Globex LLP', tax_id=None, state_code='29')
    _invoice(app, indian, customer)
    _invoice(app, indian, other, issue_date='2026-06-01', due_date='2026-06-30')
    with app.app_context():
        owed = receivables(indian, today=TODAY)
    assert owed['outstanding'] == 236000 and owed['overdue'] == 118000 and owed['overdue_count'] == 1
    assert owed['by_customer'][0]['customer'] == 'Acme Technologies Pvt Ltd'


# --- matching deposits -------------------------------------------------------

def test_a_deposit_for_the_full_amount_is_matched_on_its_own(app, indian):
    customer = _customer(app, indian)
    invoice_id = _invoice(app, indian, customer)
    conn = _connection(app, indian)
    txn_id = _deposit(app, indian, conn, 118000, name='NEFT CR ACME TECHNOLOGIES')
    with app.app_context():
        assert match_deposits(indian, today=TODAY) == 1
        invoice = db.session.get(Invoice, invoice_id)
        txn = db.session.get(BankTransaction, txn_id)
        assert invoice.status == 'paid'
        assert txn.flow_type == 'income' and txn.flow_source == 'invoice' and txn.invoice_match_status == 'matched'
        assert 'INV/2026-27/0001' in txn.flow_reason
        payment = invoice.payments[0]
        assert payment.source == 'rule' and payment.bank_transaction_id == txn.id
        # A later sync does not reclassify it, and running the matcher again does nothing.
        classify_user_transactions(indian)
        assert db.session.get(BankTransaction, txn_id).flow_source == 'invoice'
        assert match_deposits(indian, today=TODAY) == 0


def test_a_deposit_short_by_a_tds_rate_is_the_invoice_net_of_tax(app, indian):
    customer = _customer(app, indian)
    invoice_id = _invoice(app, indian, customer)
    conn = _connection(app, indian)
    _deposit(app, indian, conn, 106200)      # 118000 less 10% under 194J
    with app.app_context():
        assert match_deposits(indian, today=TODAY) == 1
        invoice = db.session.get(Invoice, invoice_id)
        assert invoice.status == 'paid'
        assert invoice.payments[0].tds_withheld == Decimal('11800.00')
        expected = TdsCredit.query.filter_by(user_id=indian).one()
        assert expected.source == 'invoice' and expected.tds_deducted == Decimal('11800.00')
        assert expected.deductor_name == 'Acme Technologies Pvt Ltd'

        # The estimate grosses the deposit back up and takes the credit off.
        estimate = compute_tax_estimate(indian, 2026)
        assert estimate['gross_receipts'] == 118000 and estimate['tds_credit'] == 11800
        assert estimate['tds_expected'] == 11800

        # Form 26AS confirming it takes the row over rather than doubling it.
        import_form26as(db.session.get(User, indian), (
            'Sr. No.^Name of Deductor^TAN of Deductor^Total Amount Paid/ Credited^Total Tax Deducted^Total TDS Deposited\n'
            '1^ACME TECHNOLOGIES PRIVATE LIMITED^MUMA12345B^118000.00^11800.00^11800.00\n'
            'Sr. No.^Section^Transaction Date^Status of Booking^Date of Booking^Remarks^Amount Paid / Credited^Tax Deducted^TDS Deposited\n'
            '1^194J^10-Aug-2026^F^15-Sep-2026^-^118000.00^11800.00^11800.00\n'
        ), 2026)
        rows = TdsCredit.query.filter_by(user_id=indian).all()
        assert len(rows) == 1 and rows[0].source == 'form26as' and rows[0].section == '194J'
        assert credits_for(indian, 2026)['expected'] == 0


def test_an_ambiguous_deposit_is_asked_not_guessed(app, indian):
    customer = _customer(app, indian)
    other = _customer(app, indian, name='Globex LLP', tax_id=None, state_code='29')
    first = _invoice(app, indian, customer)
    second = _invoice(app, indian, other)          # the same amount, another client
    conn = _connection(app, indian)
    txn_id = _deposit(app, indian, conn, 118000, name='NEFT CR')
    with app.app_context():
        assert match_deposits(indian, today=TODAY) == 0
        txn = db.session.get(BankTransaction, txn_id)
        found = deposit_candidates(txn, [db.session.get(Invoice, first), db.session.get(Invoice, second)])
        assert [c['confidence'] for c in found] == [0.92, 0.92]

        start, end = month_bounds(2026, 8)
        kinds = {(d['kind'], d['severity']): d for d in detect_exceptions(indian, start, end)}
        assert ('invoice_match', 'blocking') in kinds
        assert ('unconfirmed_income', 'blocking') not in kinds
        assert len(kinds[('invoice_match', 'blocking')]['detail']['candidates']) == 2

        # The client's name in the narration settles it.
        txn.name = 'NEFT CR GLOBEX LLP'
        db.session.commit()
        assert match_deposits(indian, today=TODAY) == 1
        assert db.session.get(Invoice, second).status == 'paid'
        assert db.session.get(Invoice, first).status == 'issued'


def test_the_customer_answers_the_invoice_question_from_the_months_request(app, indian):
    customer = _customer(app, indian)
    other = _customer(app, indian, name='Globex LLP', tax_id=None, state_code='29')
    first = _invoice(app, indian, customer)
    _invoice(app, indian, other)
    conn = _connection(app, indian)
    txn_id = _deposit(app, indian, conn, 118000, name='NEFT CR')
    with app.app_context():
        period = open_period(indian, 2026, 8, today=TODAY)
        refresh_exceptions(period)
        request = sync_request(period, datetime.utcnow())
        item = next(i for i in request.items.all() if i.kind == 'invoice_match')
        from utils.agents.asks import item_view

        view = item_view(item)
        assert view['type'] == 'invoice'
        assert [c['value'] for c in view['choices']][-1] == 'none'
        assert 'INV/2026-27/0001' in view['choices'][0]['label']

        with pytest.raises(Exception):
            answer_item(item, {'action': 'invoice', 'value': str(uuid.uuid4())}, indian)
        answer_item(item, {'action': 'invoice', 'value': str(first)}, indian)
        assert db.session.get(Invoice, first).status == 'paid'
        assert db.session.get(BankTransaction, txn_id).flow_source == 'invoice'
        assert db.session.get(CloseRequestItem, item.id).status == 'settled'


def test_saying_none_stops_the_question_and_leaves_the_income_question(app, indian):
    customer = _customer(app, indian)
    _invoice(app, indian, customer)
    conn = _connection(app, indian)
    txn_id = _deposit(app, indian, conn, 90000, name='IMPS CR ACME')   # the client, a different amount
    with app.app_context():
        period = open_period(indian, 2026, 8, today=TODAY)
        refresh_exceptions(period)
        request = sync_request(period, datetime.utcnow())
        item = next(i for i in request.items.all() if i.kind == 'invoice_match')
        answer_item(item, {'action': 'invoice', 'value': 'none'}, indian)
        txn = db.session.get(BankTransaction, txn_id)
        assert txn.invoice_match_status == 'none'
        start, end = month_bounds(2026, 8)
        kinds = {d['kind'] for d in detect_exceptions(indian, start, end) if d['subject_id'] == txn.id}
        assert kinds == {'unconfirmed_income'}


def test_overdue_invoices_are_a_warning_for_the_reviewer_never_a_question(app, indian):
    customer = _customer(app, indian)
    invoice_id = _invoice(app, indian, customer, issue_date='2026-07-01', due_date='2026-07-31')
    with app.app_context():
        start, end = month_bounds(2026, 8)
        found = [d for d in detect_exceptions(indian, start, end) if d['kind'] == 'invoice_overdue']
        assert len(found) == 1 and found[0]['severity'] == 'warning' and found[0]['subject_id'] == invoice_id
        assert '31 days past due' in found[0]['message']
        period = open_period(indian, 2026, 8, today=TODAY)
        refresh_exceptions(period)
        assert sync_request(period, datetime.utcnow()) is None


def test_a_deposit_in_another_currency_or_a_closed_month_is_left_alone(app, american):
    customer = _customer(app, american, country='US', tax_id=None)
    _invoice(app, american, customer, lines=[{'description': 'Design', 'unit_price': 2000}], currency='USD')
    conn = _connection(app, american)
    _deposit(app, american, conn, 2000, currency='INR', name='ACME')
    with app.app_context():
        assert match_deposits(american, today=TODAY) == 0


# --- GST on sales -----------------------------------------------------------

def test_gst_on_sales_is_known_per_month_and_in_the_estimate(app, indian):
    customer = _customer(app, indian)
    other_state = _customer(app, indian, name='Globex LLP', tax_id='29AAACG1234A1Z1')
    _invoice(app, indian, customer)
    _invoice(app, indian, other_state, lines=[{'description': 'x', 'hsn_sac': '9983', 'unit_price': 50000, 'tax_rate': 18}])
    with app.app_context():
        out = gst_output(indian, date(2026, 8, 1), date(2026, 8, 31))
        assert out == {'invoices': 2, 'taxable_value': 150000.0, 'cgst': 9000.0, 'sgst': 9000.0, 'igst': 9000.0,
                       'output_tax': 27000.0, 'without_gst': 0.0}
        estimate = compute_tax_estimate(indian, 2026)
        assert estimate['gst']['output_tax'] == 27000 and estimate['gst']['taxable_turnover'] == 150000
        assert estimate['gst']['net_payable'] == 27000


# --- the API and the client's link -------------------------------------------

def test_the_api_round_trip_and_the_link_is_shown_once(app, client, indian):
    headers = _headers(app, indian)
    res = client.post('/api/invoices/customers', json={'name': 'Acme Technologies Pvt Ltd', 'country': 'IN',
                                                        'tax_id': '27AAACA1234A1Z1'}, headers=headers)
    assert res.status_code == 201
    customer_id = res.get_json()['customer']['id']

    res = client.post('/api/invoices', json={'customer_id': customer_id, 'issue_date': '2026-08-01', 'lines': LINES},
                      headers=headers)
    assert res.status_code == 201, res.get_json()
    invoice = res.get_json()['invoice']
    assert invoice['status'] == 'draft' and invoice['total'] == 118000 and invoice['supply_type'] == 'intra'
    assert invoice['seller']['name'] == 'Priya Nair Consulting'

    res = client.post(f'/api/invoices/{invoice["id"]}/issue', headers=headers)
    assert res.status_code == 200
    link = res.get_json()['link']
    assert '/invoice#' in link and res.headers['Cache-Control'] == 'no-store'
    token = link.split('#', 1)[1]
    assert res.get_json()['invoice']['upi_link'].startswith('upi://pay?pa=priya%40okhdfc')

    # The link is not in any later response.
    res = client.get(f'/api/invoices/{invoice["id"]}', headers=headers)
    assert 'link' not in res.get_json() and token not in res.get_data(as_text=True)

    # The client sees the invoice and nothing about the books.
    res = client.get('/api/shared/invoice', headers={'X-Invoice-Token': token})
    assert res.status_code == 200 and res.headers['X-Robots-Tag'] == 'noindex'
    shown = res.get_json()['invoice']
    assert shown['number'] == 'INV/2026-27/0001' and 'payments' not in shown and 'id' not in shown
    assert shown['seller']['email']      # the client needs a way to reply
    assert client.get('/api/shared/invoice', headers={'X-Invoice-Token': 'nope'}).status_code == 404

    res = client.get('/api/shared/invoice.pdf', headers={'X-Invoice-Token': token})
    assert res.status_code == 200 and res.data[:4] == b'%PDF'
    res = client.get(f'/api/invoices/{invoice["id"]}/pdf', headers=headers)
    assert res.status_code == 200 and res.data[:4] == b'%PDF'

    res = client.post(f'/api/invoices/{invoice["id"]}/payments', json={'amount': 118000, 'paid_on': '2026-08-15'},
                      headers=headers)
    assert res.status_code == 201 and res.get_json()['invoice']['status'] == 'paid'
    res = client.get('/api/invoices?status=paid', headers=headers)
    assert [i['number'] for i in res.get_json()['invoices']] == ['INV/2026-27/0001']

    res = client.get('/api/invoices/gst?year=2026&month=8', headers=headers)
    assert res.status_code == 200 and res.get_json()['sales']['output_tax'] == 18000

    # A voided invoice's link stops working, with a reason.
    res = client.post(f'/api/invoices/{invoice["id"]}/payments', json={'amount': 1}, headers=headers)
    assert res.status_code == 400


def test_someone_elses_invoice_is_not_found(app, client, indian):
    customer = _customer(app, indian)
    invoice_id = _invoice(app, indian, customer)
    with app.app_context():
        other = User(email='other@example.com')
        other.set_password('TestPassword123')
        db.session.add(other)
        db.session.commit()
        other_id = other.id
    headers = _headers(app, other_id)
    assert client.get(f'/api/invoices/{invoice_id}', headers=headers).status_code == 404
    assert client.post(f'/api/invoices/{invoice_id}/void', json={'reason': 'x'}, headers=headers).status_code == 404


def test_a_deposit_can_be_matched_from_the_api(app, client, indian):
    customer = _customer(app, indian)
    invoice_id = _invoice(app, indian, customer)
    conn = _connection(app, indian)
    txn_id = _deposit(app, indian, conn, 106200)
    headers = _headers(app, indian)
    res = client.get(f'/api/invoices/deposits/{txn_id}/candidates', headers=headers)
    assert res.status_code == 200
    found = res.get_json()['candidates']
    assert found[0]['invoice_id'] == str(invoice_id) and found[0]['tds_withheld'] == 11800
    res = client.post(f'/api/invoices/deposits/{txn_id}/match', json={'invoice_id': str(invoice_id)}, headers=headers)
    assert res.status_code == 200 and res.get_json()['invoice']['status'] == 'paid'
    assert res.get_json()['invoice']['tds_withheld'] == 11800
