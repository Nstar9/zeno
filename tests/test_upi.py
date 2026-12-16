"""What UPI costs an Indian merchant.

The rule these hold: free at or below the threshold, a flat rate above it,
never more than the cap, and nothing at all in a month under the exemption.
The exemption is a cliff, so the arithmetic either side of it is the thing
most worth pinning down -- one rupee decides whether a month costs nothing
or costs every qualifying payment.
"""

import uuid
from datetime import date
from decimal import Decimal

import pytest
from flask_jwt_extended import create_access_token

from models import db, BankConnection, BankTransaction, User
from utils.crypto import encrypt_token
from utils.eligibility import save_profile
from utils.upi import (
    MDR_RULES, fee_for, looks_like_upi, looks_like_upi_charge, month_cost, overview,
    reconcile, rule_on, split_suspects,
)

RULE = MDR_RULES[0]
BEFORE = date(2026, 10, 14)
AFTER = date(2026, 10, 20)

INDIAN = {'entity_type': 'sole_proprietor', 'country': 'IN', 'primary_currency': 'INR',
          'nature': 'business', 'has_employees': False, 'holds_inventory': False,
          'multiple_currencies': False}
AMERICAN = {**INDIAN, 'country': 'US', 'primary_currency': 'USD', 'nature': None}


# --- builders ----------------------------------------------------------------

def _merchant(app, user_id, profile=INDIAN):
    with app.app_context():
        save_profile(db.session.get(User, user_id), profile)
        conn = BankConnection(user_id=user_id, provider='file', external_item_id=f'i-{uuid.uuid4()}',
                              access_token_encrypted=encrypt_token(''), institution_name='HDFC')
        db.session.add(conn)
        db.session.commit()
        return conn.id


def _credit(app, user_id, conn, amount, when=date(2026, 10, 20), name=None, flow='income',
            source='user', confidence=1.0):
    """Money in over UPI. Negative amount is Zeno's sign convention for a credit."""
    with app.app_context():
        txn = BankTransaction(
            user_id=user_id, connection_id=conn, provider='file',
            external_transaction_id=f't-{uuid.uuid4()}',
            name=name or f'UPI/CR/{uuid.uuid4().hex[:12]}/CUSTOMER/HDFC/cust@okhdfcbank/Payment',
            amount=-Decimal(str(amount)), date=when, iso_currency='INR',
            flow_type=flow, flow_source=source, flow_confidence=confidence,
        )
        db.session.add(txn)
        db.session.commit()
        return txn.id


def _debit(app, user_id, conn, amount, when=date(2026, 10, 31), name='UPI MDR CHARGES OCT 2026'):
    with app.app_context():
        txn = BankTransaction(user_id=user_id, connection_id=conn, provider='file',
                              external_transaction_id=f't-{uuid.uuid4()}', name=name,
                              amount=Decimal(str(amount)), date=when, iso_currency='INR')
        db.session.add(txn)
        db.session.commit()
        return txn.id


# --- the rule itself ---------------------------------------------------------

def test_the_rule_starts_on_its_date_and_not_before():
    assert rule_on(BEFORE) is None
    assert rule_on(RULE['effective_from']) is RULE
    assert rule_on(AFTER) is RULE
    # Nothing here is a filing position until someone has read the circular.
    assert RULE['confirmed'] is False


@pytest.mark.parametrize('amount, expected', [
    (100, '0'),           # small payment: free
    (2000, '0'),          # exactly the threshold: free, it applies *above*
    (2000.01, '8.00'),    # a paisa over: charged, and on the whole payment
    (2500, '10'),         # 0.4%
    (50000, '200'),
    (75000, '300'),       # where the percentage meets the cap
    (200000, '300'),      # and stops
])
def test_what_one_payment_costs(amount, expected):
    assert fee_for(amount, RULE) == Decimal(expected)


def test_the_cap_confirms_the_fee_is_on_the_whole_payment():
    """0.4% of ₹75,000 is exactly the ₹300 cap; of the excess it would be ₹292."""
    assert fee_for(RULE['fee_cap'] / RULE['rate'], RULE) == RULE['fee_cap']


def test_nothing_costs_anything_before_the_rule_exists():
    assert fee_for(50000, None) == Decimal('0')


def test_upi_is_recognised_in_the_narrations_banks_actually_write():
    class Row:
        def __init__(self, name, merchant=None):
            self.name, self.merchant_name = name, merchant

    assert looks_like_upi(Row('UPI/CR/612345678901/RAHUL SHARMA/SBIN/rahul@sbi/Payment'))
    assert looks_like_upi(Row('UPI-SWIGGY-swiggy@icici-ICIC0DC0099-123456789012-Food'))
    assert looks_like_upi(Row('BHIM/Collect/9988776655'))
    assert not looks_like_upi(Row('NEFT CR-HDFC0000001-ACME PVT LTD'))
    assert not looks_like_upi(Row('ATM WDL 1234'))

    assert looks_like_upi_charge(Row('UPI MDR CHARGES OCT 2026'))
    assert looks_like_upi_charge(Row('PAYMENT GATEWAY CHARGE 0925'))
    assert not looks_like_upi_charge(Row('UPI/CR/1234/CUSTOMER/Payment'))


# --- a month -----------------------------------------------------------------

def test_a_month_under_the_exemption_costs_nothing_however_large_the_payments(app, test_user):
    conn = _merchant(app, test_user)
    for amount in (30000, 40000, 25000):          # ₹95,000, all above the threshold
        _credit(app, test_user, conn, amount)
    with app.app_context():
        month = month_cost(test_user, 2026, 10, today=date(2026, 11, 2))
    assert month['received'] == 95000
    assert month['exempt'] is True
    assert month['estimated_fee'] == 0
    assert month['chargeable_count'] == 0
    # It still says what it would have cost, so the cliff is visible.
    assert month['would_be_chargeable_count'] == 3
    assert month['near_exemption'] is True
    assert month['headroom'] == 5000


def test_one_rupee_over_the_exemption_charges_every_qualifying_payment(app, test_user):
    conn = _merchant(app, test_user)
    for amount in (30000, 40000, 25000, 5001):    # ₹1,00,001
        _credit(app, test_user, conn, amount)
    _credit(app, test_user, conn, 1500)           # below the threshold: never charged
    with app.app_context():
        month = month_cost(test_user, 2026, 10, today=date(2026, 11, 2))
    assert month['exempt'] is False
    assert month['chargeable_count'] == 4
    # 0.4% of 30000 + 40000 + 25000 + 5001, the ₹1,500 payment excluded.
    assert month['estimated_fee'] == pytest.approx(400.00, abs=0.01)
    assert month['headroom'] == 0


def test_personal_transfers_are_outside_the_fee_but_count_toward_the_exemption(app, test_user):
    """The cautious reading, and both numbers are reported so a CA can settle it."""
    conn = _merchant(app, test_user)
    _credit(app, test_user, conn, 60000)                                   # a customer
    _credit(app, test_user, conn, 50000, flow='transfer')                  # own money
    with app.app_context():
        month = month_cost(test_user, 2026, 10, today=date(2026, 11, 2))
    assert month['received'] == 110000                # exemption tested on everything
    assert month['received_from_customers'] == 60000  # the fee only on customer money
    assert month['received_personal'] == 50000
    assert month['exempt'] is False
    assert month['estimated_fee'] == 240             # 0.4% of 60000 only


def test_a_month_before_the_rule_has_no_fee_at_all(app, test_user):
    conn = _merchant(app, test_user)
    _credit(app, test_user, conn, 500000, when=date(2026, 9, 12))
    with app.app_context():
        month = month_cost(test_user, 2026, 9, today=date(2026, 10, 2))
    assert month['rule'] is None
    assert month['estimated_fee'] == 0
    assert month['exempt'] is False       # no rule means no exemption to be inside


def test_a_running_month_says_it_is_a_forecast(app, test_user):
    conn = _merchant(app, test_user)
    _credit(app, test_user, conn, 250000, when=date(2026, 10, 5))
    with app.app_context():
        month = month_cost(test_user, 2026, 10, today=date(2026, 10, 20))
    assert month['in_progress'] is True
    assert month['estimated_fee'] == 300      # one payment, capped


# --- holding the rail to its rule --------------------------------------------

def test_being_charged_more_than_the_rule_says_is_surfaced(app, test_user):
    conn = _merchant(app, test_user)
    _credit(app, test_user, conn, 150000)              # over the exemption
    _debit(app, test_user, conn, 900)                  # the rule says 300 (capped)
    with app.app_context():
        found = reconcile(test_user, 2026, 10, today=date(2026, 11, 2))
    assert found['expected_fee'] == 300
    assert found['charged_seen'] == 900
    assert found['verdict'] == 'charged_more'
    assert '600' in found['message']


def test_charges_that_agree_and_charges_not_yet_taken(app, test_user):
    conn = _merchant(app, test_user)
    _credit(app, test_user, conn, 150000)
    with app.app_context():
        assert reconcile(test_user, 2026, 10, today=date(2026, 11, 2))['verdict'] == 'not_charged_yet'
    _debit(app, test_user, conn, 302)                  # within tolerance of 300
    with app.app_context():
        found = reconcile(test_user, 2026, 10, today=date(2026, 11, 2))
    assert found['verdict'] == 'agrees'


# --- the pattern nobody should be running ------------------------------------

def test_payments_split_to_duck_the_threshold_are_pointed_out(app, test_user):
    conn = _merchant(app, test_user)
    _credit(app, test_user, conn, 1200, when=date(2026, 10, 6), name='UPI/CR/1/RAVI TRADERS/HDFC/ravi@okaxis/Pay')
    _credit(app, test_user, conn, 1300, when=date(2026, 10, 6), name='UPI/CR/2/RAVI TRADERS/HDFC/ravi@okaxis/Pay')
    # An ordinary small payment from someone else is not a pattern.
    _credit(app, test_user, conn, 900, when=date(2026, 10, 7), name='UPI/CR/3/MEENA/HDFC/meena@ybl/Pay')
    with app.app_context():
        found = split_suspects(test_user, date(2026, 10, 1), date(2026, 10, 31))
    assert len(found) == 1
    assert found[0]['payer'].upper().startswith('RAVI')
    assert found[0]['total'] == 2500
    assert found[0]['payments'] == 2
    assert found[0]['fee_if_one_payment'] == 10


def test_payments_far_apart_are_just_two_sales(app, test_user):
    conn = _merchant(app, test_user)
    _credit(app, test_user, conn, 1200, when=date(2026, 10, 2), name='UPI/CR/1/RAVI TRADERS/HDFC/ravi@okaxis/Pay')
    _credit(app, test_user, conn, 1300, when=date(2026, 10, 25), name='UPI/CR/2/RAVI TRADERS/HDFC/ravi@okaxis/Pay')
    with app.app_context():
        assert split_suspects(test_user, date(2026, 10, 1), date(2026, 10, 31)) == []


# --- the whole picture -------------------------------------------------------

def test_the_overview_warns_before_the_rule_starts(app, test_user):
    conn = _merchant(app, test_user)
    _credit(app, test_user, conn, 40000, when=date(2026, 9, 10))
    with app.app_context():
        found = overview(test_user, today=date(2026, 9, 20))
    assert found['applies'] is False
    assert found['starts_on'] == '2026-10-15'
    assert 'would carry a fee' in found['headline']
    assert found['rule']['rate_percent'] == 0.4


def test_the_overview_is_for_indian_businesses_only(app, test_user, client):
    _merchant(app, test_user, AMERICAN)
    with app.app_context():
        assert overview(test_user, today=date(2026, 10, 20)) is None
        token = create_access_token(identity=str(test_user))
    res = client.get('/api/stats/upi', headers={'Authorization': f'Bearer {token}'})
    assert res.status_code == 200 and res.get_json()['applies'] is False


def test_the_endpoint_returns_the_month_and_reconciles_on_request(app, test_user, client):
    conn = _merchant(app, test_user)
    _credit(app, test_user, conn, 150000)
    _debit(app, test_user, conn, 500)
    with app.app_context():
        token = create_access_token(identity=str(test_user))
    headers = {'Authorization': f'Bearer {token}'}

    res = client.get('/api/stats/upi', headers=headers)
    assert res.status_code == 200
    body = res.get_json()
    assert body['rule']['applies_above'] == 2000
    assert body['rule']['cap_reached_at'] == 75000
    assert body['rule']['confirmed'] is False
    assert 'not tax advice' in body['disclaimer']

    res = client.get('/api/stats/upi?year=2026&month=10', headers=headers)
    assert res.get_json()['reconcile']['verdict'] in ('charged_more', 'agrees', 'not_charged_yet', 'in_progress')
