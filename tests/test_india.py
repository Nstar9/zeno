"""India as a full second jurisdiction.

The whole point of the jurisdiction layer is that country two is an addition,
not a rewrite. These tests hold the India layer to what an Indian business
actually experiences: a fiscal year, presumptive schemes with their limits,
slab tax with the rebate and cess, advance-tax instalments, GST input credit,
Indian bank statements, rupee pricing, and Books eligibility for a
proprietorship. Every rate here must be confirmed by a Chartered Accountant
before a customer relies on it; the tests pin the numbers so a change is a
decision, not an accident.
"""

import uuid
from datetime import date

import pytest

from models import db, BankConnection, BankTransaction, BusinessProfile, Receipt, User
from utils.bank_providers.statement import parse_statement, payee_from_narration
from utils.crypto import encrypt_token
from utils.eligibility import books_fit, entity_types_for, save_profile
from utils.income import classify_flow
from utils.plan_limits import get_plan_summary, market_for, tier_required_error
from utils.tax import (
    GSTIN, IN_SLABS, compute_deductions, compute_tax_estimate, current_tax_year, jurisdiction_for,
    next_payment_due, scheme_for, slab_tax, tax_year_bounds, tax_year_for, tax_year_label,
)

INDIAN = {'entity_type': 'sole_proprietor', 'country': 'IN', 'primary_currency': 'INR',
          'has_employees': False, 'holds_inventory': False, 'multiple_currencies': False}


# --- the year -------------------------------------------------------------------------

def test_the_indian_tax_year_runs_april_to_march():
    assert tax_year_bounds('IN', 2026) == (date(2026, 4, 1), date(2027, 3, 31))
    assert tax_year_bounds('US', 2026) == (date(2026, 1, 1), date(2026, 12, 31))
    assert tax_year_label('IN', 2026) == 'FY 2026-27' and tax_year_label('US', 2026) == '2026'
    assert tax_year_for('IN', date(2027, 2, 10)) == 2026        # still FY 2026-27
    assert tax_year_for('IN', date(2026, 4, 1)) == 2026
    assert tax_year_for('US', date(2027, 2, 10)) == 2027
    assert current_tax_year('IN', date(2026, 9, 13)) == 2026


# --- the tax --------------------------------------------------------------------------

def test_slab_tax_with_rebate_marginal_relief_and_cess():
    assert slab_tax(1_000_000, 2025)['tax'] == 0.0                     # rebate: nothing up to ₹12L
    twelve = slab_tax(1_200_000, 2025)
    assert twelve['tax'] == 0.0 and twelve['before_rebate'] == 60_000.0
    # Just above the limit, tax cannot exceed the income above it.
    just_over = slab_tax(1_210_000, 2025)
    assert just_over['tax'] == round(10_000 * 1.04, 2)
    # ₹25L: 20k + 40k + 60k + 80k + 100k + 30k = 3.3L, plus 4% cess.
    high = slab_tax(2_500_000, 2025)
    assert high['before_rebate'] == 330_000.0 and high['rebate'] == 0.0
    assert high['cess'] == 13_200.0 and high['tax'] == 343_200.0
    assert high['slabs_confirmed'] is True
    assert slab_tax(0, 2025)['tax'] == 0.0


def test_unconfirmed_years_reuse_the_last_confirmed_slabs_and_say_so():
    assert IN_SLABS[2026]['confirmed'] is False
    result = slab_tax(2_500_000, 2026)
    assert result['tax'] == slab_tax(2_500_000, 2025)['tax'] and result['slabs_confirmed'] is False
    assert slab_tax(2_500_000, 2031)['slabs_year'] == 2025
    assert 'section 87A' in slab_tax(1_000_000, 2025)['note']
    from utils.tax import inr
    assert (inr(1_200_000), inr(75_00_000), inr(999), inr(3_00_00_000)) == ('₹12,00,000', '₹75,00,000', '₹999', '₹3,00,00,000')


def _profile(**overrides):
    return BusinessProfile(**{**INDIAN, **overrides})


def test_the_scheme_follows_what_the_business_does_and_its_size():
    from utils.tax import get_jurisdiction

    rules = get_jurisdiction('IN')
    professional = scheme_for(rules, _profile(nature='profession'), 3_000_000)
    assert (professional['scheme'], professional['section'], professional['deemed_profit']) == ('professional', '44ADA', 0.5)
    assert professional['assumed'] is False

    business = scheme_for(rules, _profile(nature='business'), 3_000_000)
    assert (business['section'], business['deemed_profit']) == ('44AD', 0.06)

    too_big = scheme_for(rules, _profile(nature='profession'), 8_000_000)
    assert too_big['scheme'] == 'regular' and '44ADA' in too_big['reason']

    assumed = scheme_for(rules, _profile(nature=None), 1_000_000)
    assert assumed['scheme'] == 'professional' and assumed['assumed'] is True

    company = scheme_for(rules, _profile(entity_type='private_limited'), 1_000_000)
    assert (company['scheme'], company['rate']) == ('flat', 0.25)
    assert scheme_for(rules, _profile(entity_type='llp'), 1_000_000)['rate'] == 0.30
    assert scheme_for(rules, None, 1_000_000)['scheme'] == 'professional'


def _indian_year(app, user_id, receipts_total=3_000_000, expenses=600_000, nature='profession', **profile):
    with app.app_context():
        user = db.session.get(User, user_id)
        save_profile(user, {**INDIAN, 'nature': nature, **profile})
        conn = BankConnection(user_id=user_id, provider='file', external_item_id=f'i-{uuid.uuid4()}',
                              access_token_encrypted=encrypt_token(''), institution_name='HDFC')
        db.session.add(conn)
        db.session.flush()
        db.session.add(BankTransaction(user_id=user_id, connection_id=conn.id, provider='file',
                                       external_transaction_id=f't-{uuid.uuid4()}', name='NEFT CR-ACME PVT LTD',
                                       amount=-receipts_total, date=date(2026, 6, 10), iso_currency='INR',
                                       flow_type='income', flow_source='user'))
        # A March 2026 deposit belongs to FY 2025-26, not this year.
        db.session.add(BankTransaction(user_id=user_id, connection_id=conn.id, provider='file',
                                       external_transaction_id=f't-{uuid.uuid4()}', name='NEFT CR-OLD CLIENT',
                                       amount=-999_999, date=date(2026, 3, 20), iso_currency='INR',
                                       flow_type='income', flow_source='user'))
        db.session.add_all([
            Receipt(user_id=user_id, vendor_name='WeWork', amount=expenses, currency='INR',
                    category='Utilities', transaction_date=date(2026, 5, 1), processing_status='manual',
                    is_verified=True, tax_amount=round(expenses * 18 / 118, 2), supplier_tax_id='27AABCW1234F1Z5'),
            Receipt(user_id=user_id, vendor_name='Chai stall', amount=200, currency='INR',
                    category='Meals & Entertainment', transaction_date=date(2026, 5, 2),
                    processing_status='manual', tax_amount=10),                     # no GSTIN: no credit
        ])
        db.session.commit()


def test_a_professional_is_estimated_under_44ada_for_the_fiscal_year(app, test_user):
    _indian_year(app, test_user)
    with app.app_context():
        estimate = compute_tax_estimate(test_user, today=date(2026, 9, 13))
        assert (estimate['jurisdiction'], estimate['currency'], estimate['year_label']) == ('IN', 'INR', 'FY 2026-27')
        assert estimate['business_income'] == 3_000_000.0            # the March deposit is last year's
        assert estimate['scheme']['section'] == '44ADA'
        assert estimate['estimated_net_profit'] == 1_500_000.0        # 50% deemed profit
        assert estimate['actual_net_profit'] == 3_000_000.0 - 600_200.0
        # Tax on ₹15L: 20k (4–8L at 5%) + 40k (8–12L at 10%) + 45k (12–15L at 15%) = 1.05L, plus 4% cess.
        assert estimate['estimated_set_aside'] == 109_200.0
        assert estimate['rate_is_effective'] is True and estimate['set_aside_rate'] == round(109_200 / 1_500_000, 4)
        assert estimate['payment_name'] == 'advance tax'
        # A presumptive taxpayer pays once, by 15 March.
        assert estimate['next_payment_due']['due_date'] == '2027-03-15'
        assert estimate['next_payment_due']['label'] == 'Instalment 4'
        assert 'not been confirmed' in estimate['disclaimer']
        assert 'Chartered Accountant' in estimate['disclaimer']


def test_gst_input_credit_counts_only_invoices_with_a_gstin(app, test_user):
    _indian_year(app, test_user, tax_registration='27ABCDE1234F1Z5')
    with app.app_context():
        deductions = compute_deductions(test_user, 2026)
        assert deductions['line_label'] == 'P&L head'
        assert deductions['gst'] == {
            'input_credit': round(600_000 * 18 / 118, 2), 'invoices_with_gstin': 1, 'invoices_with_tax': 2,
            'note': "Only invoices that carry the supplier's GSTIN count towards input credit.",
        }
        estimate = compute_tax_estimate(test_user, 2026)
        assert estimate['gst']['registered'] is True and estimate['gst']['return_name'] == 'GSTR-3B'
        # Meals are not limited in India.
        assert deductions['potential_deductions'] == deductions['total_expenses']
        assert deductions['set_aside_rate'] is None


def test_a_business_above_the_limit_keeps_books(app, test_user):
    _indian_year(app, test_user, receipts_total=35_000_000, expenses=20_000_000, nature='business')
    with app.app_context():
        estimate = compute_tax_estimate(test_user, 2026)
        assert estimate['scheme']['scheme'] == 'regular'
        assert estimate['estimated_net_profit'] == 35_000_000.0 - 20_000_200.0
        # Regular taxpayers pay in four instalments.
        assert estimate['next_payment_due']['cumulative_share'] in (0.15, 0.45, 0.75, 1.0)


def test_a_company_pays_a_flat_rate_with_cess(app, test_user):
    _indian_year(app, test_user, receipts_total=5_000_000, expenses=1_000_000, entity_type='private_limited')
    with app.app_context():
        estimate = compute_tax_estimate(test_user, 2026)
        assert estimate['scheme']['scheme'] == 'flat'
        assert estimate['estimated_set_aside'] == round((5_000_000 - 1_000_200) * 0.25 * 1.04, 2)


def test_advance_tax_instalments_and_shares():
    first = next_payment_due(date(2026, 9, 13), 'IN')
    assert (first['due_date'], first['label'], first['cumulative_share']) == ('2026-09-15', 'Instalment 2', 0.45)
    assert next_payment_due(date(2026, 9, 16), 'IN')['due_date'] == '2026-12-15'
    assert next_payment_due(date(2027, 1, 1), 'IN')['due_date'] == '2027-03-15'
    assert next_payment_due(date(2026, 9, 13), 'IN', scheme='professional')['due_date'] == '2027-03-15'
    us = next_payment_due(date(2026, 9, 13), 'US')
    assert (us['label'], us['payment_name']) == ('Q3', 'estimated tax')


def test_the_jurisdiction_comes_from_the_business_profile(app, test_user):
    with app.app_context():
        assert jurisdiction_for(test_user) == 'US'
        save_profile(db.session.get(User, test_user), INDIAN)
        assert jurisdiction_for(test_user) == 'IN'
        save_profile(db.session.get(User, test_user), {**INDIAN, 'country': 'GB', 'primary_currency': 'GBP'})
        assert jurisdiction_for(test_user) == 'US'            # not implemented: the default, not a crash


# --- reminders -----------------------------------------------------------------------------

def test_indian_customers_are_reminded_on_their_own_calendar(app, test_user, monkeypatch):
    from utils.tasks import CollectingBackend, reset_queue
    from utils.tax_reminders import sweep_tax_deadlines

    _indian_year(app, test_user)
    with app.app_context():
        user = db.session.get(User, test_user)
        user.subscription_status, user.plan_tier = 'active', 'tax'
        db.session.commit()
        reset_queue()
        app._zeno_queue = CollectingBackend()
        try:
            # 15 September is a US Q3 date and an Indian second instalment --
            # but this professional pays once, in March.
            assert sweep_tax_deadlines({'today': '2026-09-12'}) == 0
            assert sweep_tax_deadlines({'today': '2027-03-01'}) == 1
            payload = app._zeno_queue.queued[0]['payload']
            assert (payload['due_date'], payload['label'], payload['payment_name']) == ('2027-03-15', 'Instalment 4', 'advance tax')
        finally:
            reset_queue()


def test_the_reminder_subject_names_the_payment(app):
    from utils.tax_reminders import _subject

    assert _subject(14, 4, 'Instalment 4', 'advance tax') == 'Instalment 4 advance tax is due in 14 days'
    assert _subject(0, 3) == 'Q3 estimated tax is due today'


# --- Indian bank statements --------------------------------------------------------------------

HDFC = """Date,Narration,Chq./Ref.No.,Value Dt,Withdrawal Amt.,Deposit Amt.,Closing Balance
03/06/2026,UPI-SWIGGY-swiggy@icici-ICIC0DC0099-123456789012-Food,0000123456789012,03/06/2026,450.00,,120000.00
05/06/2026,NEFT CR-HDFC0000001-ACME PVT LTD-ARJUN MEHTA-N156260001234,N156260001234,05/06/2026,,150000.00,270000.00
07/06/2026,POS 412345XXXXXX1234 AMAZON PAY INDIA,,07/06/2026,2999.00,,267001.00
"""

KOTAK = """Sl. No.,Date,Description,Chq / Ref number,Amount,Dr / Cr,Balance
1,02-06-2026,UPI/P2M/123456789012/ZOMATO/HDFC/zomato@hdfcbank,UPI-123456789012,350.00,DR,50000.00
2,04-06-2026,IMPS/P2A/612312345678/RAHUL SHARMA/SBIN/Rent,IMPS-612312345678,25000.00,CR,75000.00
"""

SBI = """Txn Date,Value Date,Description,Ref No./Cheque No.,Debit,Credit,Balance
01/06/2026,01/06/2026,TO TRANSFER-UPI/DR/123456789012/SWIGGY/ICIC/swiggy@icici/Pay,,450.00,,10000.00
02/06/2026,02/06/2026,BY TRANSFER-NEFT*HDFC0000001*N156260001234*ACME PVT LTD--,,,90000.00,100000.00
"""


def test_an_hdfc_statement_parses_with_payees_and_rupees():
    result = parse_statement(HDFC, currency='INR', day_first=True)
    rows = result.transactions
    assert [t.amount for t in rows] == [450.0, -150000.0, 2999.0]
    assert [t.merchant_name for t in rows] == ['SWIGGY', 'ACME PVT LTD', 'AMAZON PAY INDIA']
    assert {t.currency for t in rows} == {'INR'} and rows[0].date == date(2026, 6, 3)
    assert 'Amounts taken to be in INR.' in result.assumptions
    assert 'Dates read as DD/MM/YYYY.' in result.assumptions


def test_a_kotak_statement_with_a_dr_cr_column_parses():
    result = parse_statement(KOTAK, currency='INR', day_first=True)
    rows = result.transactions
    assert [(t.amount, t.merchant_name) for t in rows] == [(350.0, 'ZOMATO'), (-25000.0, 'RAHUL SHARMA')]
    assert 'The Dr/Cr column says which way each amount went.' in result.assumptions


def test_an_sbi_statement_parses():
    rows = parse_statement(SBI, currency='INR', day_first=True).transactions
    assert [(t.amount, t.merchant_name) for t in rows] == [(450.0, 'SWIGGY'), (-90000.0, 'ACME PVT LTD')]


def test_the_country_settles_ambiguous_dates_when_the_data_cannot():
    ambiguous = "Date,Description,Amount\n03/06/2026,UPI-SWIGGY-swiggy@icici,-450.00\n05/06/2026,Coffee,-120.00\n"
    assert parse_statement(ambiguous, day_first=True).transactions[0].date == date(2026, 6, 3)
    assert parse_statement(ambiguous, day_first=False).transactions[0].date == date(2026, 3, 6)
    from utils.bank_providers.base import BankProviderError

    with pytest.raises(BankProviderError):
        parse_statement(ambiguous)


@pytest.mark.parametrize('narration, payee', [
    ('UPI-SWIGGY-swiggy@icici-ICIC0DC0099-123456789012-Food', 'SWIGGY'),
    ('UPI/123456789012/Payment/zomato@hdfcbank/HDFC Bank', None),      # nothing but rails and a VPA
    ('IMPS/P2A/612312345678/RAHUL SHARMA/SBIN/Rent', 'RAHUL SHARMA'),
    ('POS 412345XXXXXX1234 AMAZON PAY INDIA', 'AMAZON PAY INDIA'),
    ('ATW-512345XXXXXX9876-S1ACAB12-MUMBAI', 'MUMBAI'),
    ('NEFT CR-HDFC0000001-ACME PVT LTD-ARJUN MEHTA-N156260001234', 'ACME PVT LTD'),
    ('Blue Bottle Coffee', None),
    ('CHECK 1042', None),
])
def test_payees_are_read_out_of_narrations(narration, payee):
    assert payee_from_narration(narration) == payee


def test_indian_deposits_are_classified_sensibly():
    class T:
        def __init__(self, name, amount):
            self.name, self.merchant_name, self.amount = name, None, amount

    assert classify_flow(T('RAZORPAY SOFTWARE PVT LTD SETTLEMENT', -50000))[0] == 'income'
    assert classify_flow(T('NEFT CR-ACME PVT LTD', -50000))[0] == 'income'
    assert classify_flow(T('IMPS/P2A/SELF/SBIN', -50000))[0] == 'transfer'
    assert classify_flow(T('SAL CREDIT JUN 2026 INFOSYS', -80000))[0] == 'payroll'
    assert classify_flow(T('INT.PD:12345', -412))[0] == 'other'


# --- the business profile, Books and pricing -----------------------------------------------------

def test_an_indian_proprietorship_fits_zeno_books(app, test_user):
    with app.app_context():
        user = db.session.get(User, test_user)
        fit = books_fit(user)
        assert 'IN' in fit['countries'] and 'IN' in fit['rules_by_country']
        save_profile(user, {**INDIAN, 'nature': 'profession', 'tax_registration': '27abcde1234f1z5'})
        fit = books_fit(user)
        assert fit['eligible'] is True
        assert fit['rules'][0] == 'A proprietorship — an individual running the business'
        assert fit['profile']['tax_registration'] == '27ABCDE1234F1Z5'
        assert [e['value'] for e in fit['entity_types']] == ['sole_proprietor', 'partnership', 'llp', 'private_limited', 'opc', 'other']
        assert fit['entity_types'][0]['label'] == 'Proprietorship (an individual)'

        save_profile(user, {**INDIAN, 'entity_type': 'private_limited'})
        assert [r['code'] for r in books_fit(user)['reasons']] == ['entity']
        save_profile(user, {**INDIAN, 'primary_currency': 'USD'})
        assert [r['code'] for r in books_fit(user)['reasons']] == ['currency']


def test_a_bad_gstin_is_refused_and_us_entities_are_not_offered_in_india(app, test_user):
    from utils.eligibility import EligibilityError

    with app.app_context():
        with pytest.raises(EligibilityError):
            save_profile(db.session.get(User, test_user), {**INDIAN, 'tax_registration': 'GST123'})
    assert GSTIN.match('27ABCDE1234F1Z5') and not GSTIN.match('27ABCDE1234F1Y5')
    assert 'single_member_llc' not in [e['value'] for e in entity_types_for('IN')]
    assert 'llp' not in [e['value'] for e in entity_types_for('US')]


def test_indian_businesses_are_priced_in_rupees(app, test_user):
    with app.app_context():
        user = db.session.get(User, test_user)
        assert market_for(user) == 'US' and get_plan_summary(user)['currency'] == 'USD'
        save_profile(user, INDIAN)
        summary = get_plan_summary(user)
        assert (summary['market'], summary['currency'], summary['currency_symbol']) == ('IN', 'INR', '₹')
        assert summary['prices']['tax'] == {'monthly': 499, 'annual': 4990}
        assert summary['prices_by_market']['US']['tax']['monthly'] == 29
        assert '₹499/mo' in tier_required_error(user, 'Bank sync')['message']


def test_the_tax_page_defaults_to_the_customers_own_tax_year(app, client, auth_headers, test_user):
    _indian_year(app, test_user)
    with app.app_context():
        user = db.session.get(User, test_user)
        user.subscription_status, user.plan_tier = 'active', 'tax'
        db.session.commit()
    estimate = client.get('/api/stats/tax-estimate', headers=auth_headers).json
    assert estimate['year_label'].startswith('FY ') and estimate['currency'] == 'INR'
    income = client.get('/api/stats/income', headers=auth_headers).json
    assert income['jurisdiction'] == 'IN'
    assert client.get('/api/stats/tax-estimate?year=soon', headers=auth_headers).status_code == 400


def test_the_accountant_package_speaks_the_customers_form(app, test_user):
    from io import BytesIO

    from openpyxl import load_workbook

    from utils.accountant_package import build_accountant_package, year_in_books

    _indian_year(app, test_user)
    with app.app_context():
        user = db.session.get(User, test_user)
        books = year_in_books(user, 2026)
        assert (books['year_label'], books['currency']) == ('FY 2026-27', 'INR')
        assert books['business_income'] == 3_000_000.0
        assert [l['line'] for l in books['lines']] == ['Business promotion', 'Electricity, phone & internet']
        sheet = load_workbook(BytesIO(build_accountant_package(user, 2026).read()))['Summary']
        assert sheet['A1'].value == 'ITR-3 / ITR-4 summary — FY 2026-27'


def test_a_gst_invoice_is_read_with_its_tax_and_gstin(app):
    from utils.ai_extractor import normalize

    reading = normalize({'vendor': 'WeWork India', 'amount': 11800, 'currency': 'inr', 'date': '2026-05-01',
                         'category': 'Utilities', 'tax_amount': 1800, 'tax_id': '27-aabcw1234f-1z5',
                         'invoice_number': 'INV/2026/0042', 'confidence': 0.9}, today=date(2026, 9, 13))
    assert (reading['tax_amount'], reading['tax_id'], reading['invoice_number']) == (1800.0, '27AABCW1234F1Z5', 'INV/2026/0042')
    assert reading['currency'] == 'INR'
    # Tax larger than the total is a misreading, not a fact.
    assert normalize({'amount': 100, 'tax_amount': 118}, today=date(2026, 9, 13))['tax_amount'] is None
