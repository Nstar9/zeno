"""TDS credit from Form 26AS.

Deposits arrive net of the tax clients withheld, and that tax is money already
paid. These tests hold the import to being tolerant of the file and strict
about the arithmetic: the same certificate is never counted twice, receipts
are grossed back up before a presumptive scheme is applied, and the credit
comes off the tax at the end.
"""

import uuid
from datetime import date
from decimal import Decimal

import pytest

from models import db, BankConnection, BankTransaction, TdsCredit, User
from utils.crypto import encrypt_token
from utils.eligibility import save_profile
from utils.tax import compute_tax_estimate
from utils.tds import TdsError, add_manual_credit, credits_for, import_form26as, parse_form26as

INDIAN = {'entity_type': 'sole_proprietor', 'country': 'IN', 'primary_currency': 'INR', 'nature': 'profession',
          'has_employees': False, 'holds_inventory': False, 'multiple_currencies': False}

# The TRACES text export: carets, a deductor line, then transaction lines.
CARET = """Form 26AS - Annual Tax Statement under Section 203AA
PART A - Details of Tax Deducted at Source
Sr. No.^Name of Deductor^TAN of Deductor^Total Amount Paid/ Credited^Total Tax Deducted^Total TDS Deposited
1^ACME TECHNOLOGIES PRIVATE LIMITED^MUMA12345B^500000.00^50000.00^50000.00
Sr. No.^Section^Transaction Date^Status of Booking^Date of Booking^Remarks^Amount Paid / Credited^Tax Deducted^TDS Deposited
1^194J^30-Jun-2026^F^15-Jul-2026^-^300000.00^30000.00^30000.00
2^194J^30-Apr-2026^F^15-May-2026^-^200000.00^20000.00^20000.00
2^GLOBEX CONSULTING LLP^DELG67890C^100000.00^2000.00^2000.00
1^194C^10-Mar-2026^F^07-Apr-2026^-^100000.00^2000.00^2000.00
"""

# The same statement as CSV, quoted.
CSV = """"Sr. No.","Name of Deductor","TAN of Deductor","Total Amount Paid/ Credited","Total Tax Deducted","Total TDS Deposited"
"1","ACME TECHNOLOGIES PRIVATE LIMITED","MUMA12345B","500000.00","50000.00","50000.00"
"Sr. No.","Section","Transaction Date","Status of Booking","Date of Booking","Remarks","Amount Paid / Credited","Tax Deducted","TDS Deposited"
"1","194J","30-Jun-2026","F","15-Jul-2026","-","300000.00","30000.00","30000.00"
"2","194J","30-Apr-2026","F","15-May-2026","-","200000.00","20000.00","20000.00"
"""


def test_the_traces_text_export_is_read():
    rows = parse_form26as(CARET)
    assert [(r['deductor_name'], r['deductor_tan'], r['section'], r['transaction_date'],
             r['amount_paid'], r['tds_deducted']) for r in rows] == [
        ('ACME TECHNOLOGIES PRIVATE LIMITED', 'MUMA12345B', '194J', date(2026, 6, 30), Decimal('300000.00'), Decimal('30000.00')),
        ('ACME TECHNOLOGIES PRIVATE LIMITED', 'MUMA12345B', '194J', date(2026, 4, 30), Decimal('200000.00'), Decimal('20000.00')),
        ('GLOBEX CONSULTING LLP', 'DELG67890C', '194C', date(2026, 3, 10), Decimal('100000.00'), Decimal('2000.00')),
    ]


def test_the_csv_export_and_a_windows_encoded_file_are_read():
    assert len(parse_form26as(CSV)) == 2
    assert len(parse_form26as(CSV.encode('cp1252'))) == 2


def test_the_pdf_and_an_empty_file_are_refused_with_directions():
    with pytest.raises(TdsError) as pdf:
        parse_form26as(b'%PDF-1.7 ...')
    assert 'Text' in str(pdf.value)
    with pytest.raises(TdsError):
        parse_form26as('Nothing here\n')


def _indian_user(app, user_id, deposits=900_000):
    with app.app_context():
        user = db.session.get(User, user_id)
        save_profile(user, INDIAN)
        conn = BankConnection(user_id=user_id, provider='file', external_item_id=f'i-{uuid.uuid4()}',
                              access_token_encrypted=encrypt_token(''), institution_name='HDFC')
        db.session.add(conn)
        db.session.flush()
        db.session.add(BankTransaction(user_id=user_id, connection_id=conn.id, provider='file',
                                       external_transaction_id=f't-{uuid.uuid4()}', name='NEFT CR-ACME',
                                       amount=-deposits, date=date(2026, 7, 1), iso_currency='INR',
                                       flow_type='income', flow_source='user'))
        db.session.commit()


def test_importing_is_idempotent_and_files_each_entry_in_its_own_year(app, test_user):
    _indian_user(app, test_user)
    with app.app_context():
        user = db.session.get(User, test_user)
        first = import_form26as(user, CARET, 2026)
        assert first == {'added': 3, 'already_recorded': 0, 'years': [2025, 2026]}   # March is last year
        again = import_form26as(user, CARET, 2026)
        assert again == {'added': 0, 'already_recorded': 3, 'years': []}
        assert TdsCredit.query.filter_by(user_id=test_user).count() == 3

        this_year = credits_for(test_user, 2026)
        assert (this_year['total'], this_year['amount_paid'], len(this_year['entries'])) == (50_000.0, 500_000.0, 2)
        assert credits_for(test_user, 2025)['total'] == 2_000.0


def test_the_credit_grosses_up_receipts_and_comes_off_the_tax(app, test_user):
    # ₹9L landed in the bank after ₹1L of TDS: ₹10L of receipts.
    _indian_user(app, test_user, deposits=900_000)
    with app.app_context():
        user = db.session.get(User, test_user)
        before = compute_tax_estimate(test_user, 2026)
        assert (before['gross_receipts'], before['tds_credit']) == (900_000.0, 0.0)

        add_manual_credit(user, 2026, 'Acme Technologies', '100000', amount_paid='1000000', section='194j')
        after = compute_tax_estimate(test_user, 2026)
        assert after['business_income'] == 900_000.0
        assert after['gross_receipts'] == 1_000_000.0
        assert after['estimated_net_profit'] == 500_000.0          # 44ADA on the grossed-up receipts
        assert after['estimated_tax'] == 0.0                        # within the rebate
        assert after['tds_credit'] == 100_000.0 and after['tds_entries'] == 1
        assert after['estimated_set_aside'] == 0.0                  # never negative: a refund is the CA's job


def test_a_big_year_shows_tax_less_tds(app, test_user):
    _indian_user(app, test_user, deposits=2_700_000)              # ₹30L of receipts less 10% TDS
    with app.app_context():
        user = db.session.get(User, test_user)
        add_manual_credit(user, 2026, 'Acme', 300_000, amount_paid=3_000_000, section='194J')
        estimate = compute_tax_estimate(test_user, 2026)
        assert estimate['gross_receipts'] == 3_000_000.0
        assert estimate['estimated_net_profit'] == 1_500_000.0
        assert estimate['estimated_tax'] == 109_200.0
        assert estimate['estimated_set_aside'] == 0.0               # ₹3L withheld covers ₹1.09L of tax


@pytest.mark.parametrize('kwargs', [
    dict(deductor_name='A', tds_deducted=100),
    dict(deductor_name='Acme', tds_deducted='ten thousand'),
    dict(deductor_name='Acme', tds_deducted=0),
    dict(deductor_name='Acme', tds_deducted=100, amount_paid=50),
    dict(deductor_name='Acme', tds_deducted=100, section='ABC'),
])
def test_a_manual_credit_is_checked(app, test_user, kwargs):
    with app.app_context():
        with pytest.raises(TdsError):
            add_manual_credit(db.session.get(User, test_user), 2026, **kwargs)
        assert TdsCredit.query.count() == 0


def test_the_api_records_imports_and_removes_only_the_owners_credits(app, client, auth_headers, test_user):
    _indian_user(app, test_user)
    assert client.get('/api/account/tds', headers=auth_headers).json['total'] == 0.0

    imported = client.post('/api/account/tds/import', headers=auth_headers, json={'text': CSV})
    assert imported.status_code == 200 and imported.json['added'] == 2
    assert imported.json['credits']['total'] == 50_000.0

    refused = client.post('/api/account/tds/import', headers=auth_headers, json={'text': 'nothing'})
    assert refused.status_code == 400 and refused.json['code'] == 'TDS_NOT_RECORDED'

    added = client.post('/api/account/tds', headers=auth_headers,
                        json={'deductor_name': 'Globex', 'tds_deducted': 2500, 'section': '194C'})
    assert added.status_code == 201 and added.json['total'] == 52_500.0
    credit_id = next(e['id'] for e in added.json['entries'] if e['deductor_name'] == 'Globex')

    with app.app_context():
        other = User(email='other@zeno.test', full_name='Other')
        db.session.add(other)
        db.session.commit()
        from flask_jwt_extended import create_access_token
        other_headers = {'Authorization': f'Bearer {create_access_token(identity=str(other.id))}'}
    assert client.delete(f'/api/account/tds/{credit_id}', headers=other_headers).status_code == 404
    assert client.delete(f'/api/account/tds/{credit_id}', headers=auth_headers).json['total'] == 50_000.0

    estimate = client.get('/api/stats/tax-estimate', headers={**auth_headers}).json
    assert estimate.get('code') == 'PLAN_REQUIRED' or estimate['tds_credit'] == 50_000.0
