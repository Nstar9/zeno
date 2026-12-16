"""Income classification and the tax set-aside.

The failure that matters here is not a crash. It is a plausible-looking wrong
number: a transfer between the customer's own accounts counted as income
inflates the set-aside, and someone reserves money they do not owe. Most of
these tests exist to keep specific kinds of money *out* of income.
"""

from datetime import date, timedelta

import pytest

from models import db, BankConnection, BankTransaction, Receipt
from utils.crypto import encrypt_token
from utils.income import (
    INCOME,
    OTHER,
    PAYROLL,
    REFUND,
    SOURCE_RULE,
    SOURCE_USER,
    TRANSFER,
    classify_flow,
    classify_user_transactions,
    compute_income,
    set_flow_type,
)
from utils.tax import compute_tax_estimate, next_payment_due


class Txn:
    """A bank transaction, without the database."""

    def __init__(self, name, amount, merchant_name=None, txn_date=None):
        self.name = name
        self.merchant_name = merchant_name
        self.amount = amount
        self.date = txn_date or date(2026, 5, 1)


def kind(name, amount=-1000.0, **kwargs):
    return classify_flow(Txn(name, amount, **kwargs))[0]


# --- what must never be counted as income ---------------------------------

@pytest.mark.parametrize('name', [
    'ONLINE BANKING TRANSFER FROM CHK 4432',
    'Internal Transfer',
    'XFER TO SAVINGS',
    'CREDIT CARD PAYMENT THANK YOU',
    'AUTOPAY PAYMENT',
])
def test_transfers_are_not_income(name):
    assert kind(name) == TRANSFER


@pytest.mark.parametrize('name', [
    'AMAZON REFUND', 'RETURN - BEST BUY', 'REVERSAL OF CHARGE', 'CHARGEBACK',
])
def test_refunds_are_not_income(name):
    """A refund gives back money already spent. Counting it adds income that
    never existed and leaves the original expense deducted as well."""
    assert kind(name) == REFUND


@pytest.mark.parametrize('name', [
    'ADP PAYROLL DEP', 'GUSTO PAY', 'PAYCHEX DIRECT DEP', 'RIPPLING PAYROLL',
])
def test_payroll_is_not_self_employment_income(name):
    """W-2 wages are taxed and withheld at source. Counting them as Schedule C
    income roughly doubles the set-aside for anyone freelancing on the side."""
    assert kind(name) == PAYROLL


@pytest.mark.parametrize('name', [
    'INTEREST PAYMENT', 'IRS TREAS TAX REF', 'CASHBACK REWARD', 'SBA LOAN DISBURSEMENT',
])
def test_interest_refunds_and_loans_are_not_income(name):
    assert kind(name) == OTHER


def test_a_deposit_mirroring_a_withdrawal_is_a_transfer():
    """Same amount out and back within days is almost always one person moving
    their own money, whatever the description says."""
    flow, confidence, reason = classify_flow(
        Txn('DEPOSIT', -2500.00), counterpart_amounts=[2500.00]
    )
    assert flow == TRANSFER
    assert 'own money' in reason


# --- what should be counted ------------------------------------------------

@pytest.mark.parametrize('name', [
    'STRIPE TRANSFER', 'PADDLE PAYOUT', 'UPWORK PAYMENT', 'Client payment - invoice 44',
    'PAYPAL TRANSFER', 'DEEL INC', 'WISE PAYMENT',
])
def test_platform_and_client_payments_are_income(name):
    assert kind(name) == INCOME


def test_an_unidentified_deposit_counts_but_flags_itself():
    """The common case for a freelancer is that money in is money earned. We
    count it, at low confidence, so it lands in the review queue."""
    flow, confidence, reason = classify_flow(Txn('DEPOSIT 8823', -900.0))
    assert flow == INCOME
    assert confidence < 0.7
    assert 'could not identify' in reason


def test_outflows_are_expenses():
    assert kind('WHOLE FOODS', amount=64.20) == 'expense'


def test_every_classification_explains_itself():
    """The "why does Zeno think this?" answer is part of the contract."""
    for name in ('STRIPE TRANSFER', 'ADP PAYROLL', 'AMAZON REFUND', 'XFER TO SAVINGS'):
        _flow, _confidence, reason = classify_flow(Txn(name, -100.0))
        assert reason and reason[0].isupper() and reason.endswith('.')


def test_a_word_is_not_matched_inside_another_word():
    """"INTERESTING DESIGN CO" is a client, not bank interest."""
    assert kind('INTERESTING DESIGN CO') == INCOME


# --- persistence and the correction loop ----------------------------------

def _connection(app, user_id):
    with app.app_context():
        conn = BankConnection(
            user_id=user_id,
            external_item_id=f'item-{user_id}',
            access_token_encrypted=encrypt_token('access-token'),
            institution_name='Tartan Bank',
        )
        db.session.add(conn)
        db.session.commit()
        return conn.id


def _txn(app, user_id, connection_id, name, amount, txn_date=None, suffix=''):
    with app.app_context():
        row = BankTransaction(
            user_id=user_id,
            connection_id=connection_id,
            external_transaction_id=f'{name}-{amount}{suffix}',
            name=name,
            amount=amount,
            date=txn_date or date(2026, 5, 1),
        )
        db.session.add(row)
        db.session.commit()
        return row.id


def test_classification_persists_with_its_reason(app, test_user):
    conn = _connection(app, test_user)
    txn_id = _txn(app, test_user, conn, 'STRIPE TRANSFER', -1200.00)

    with app.app_context():
        classify_user_transactions(test_user)
        txn = db.session.get(BankTransaction, txn_id)

        assert txn.flow_type == INCOME
        assert txn.flow_source == SOURCE_RULE
        assert txn.flow_reason
        assert float(txn.flow_confidence) > 0


def test_a_customer_decision_survives_the_next_sync(app, test_user):
    """The correction loop. Without this the estimate never converges."""
    conn = _connection(app, test_user)
    txn_id = _txn(app, test_user, conn, 'DEPOSIT 4471', -5000.00)

    with app.app_context():
        classify_user_transactions(test_user)
        txn = db.session.get(BankTransaction, txn_id)
        assert txn.flow_type == INCOME

        set_flow_type(txn, TRANSFER)      # "that was me moving my own money"
        db.session.commit()

        classify_user_transactions(test_user)   # a later sync re-runs the rules
        txn = db.session.get(BankTransaction, txn_id)

        assert txn.flow_type == TRANSFER
        assert txn.flow_source == SOURCE_USER


def test_set_flow_type_rejects_an_unknown_kind(app, test_user):
    conn = _connection(app, test_user)
    txn_id = _txn(app, test_user, conn, 'DEPOSIT', -10.0)
    with app.app_context():
        txn = db.session.get(BankTransaction, txn_id)
        with pytest.raises(ValueError, match='unknown flow type'):
            set_flow_type(txn, 'lottery')


# --- the totals ------------------------------------------------------------

def test_income_counts_only_business_income(app, test_user):
    conn = _connection(app, test_user)
    _txn(app, test_user, conn, 'STRIPE TRANSFER', -1000.00, suffix='a')
    _txn(app, test_user, conn, 'UPWORK PAYMENT', -500.00, suffix='b')
    _txn(app, test_user, conn, 'XFER TO SAVINGS', -3000.00, suffix='c')
    _txn(app, test_user, conn, 'ADP PAYROLL DEP', -4000.00, suffix='d')
    _txn(app, test_user, conn, 'AMAZON REFUND', -60.00, suffix='e')
    _txn(app, test_user, conn, 'WHOLE FOODS', 64.20, suffix='f')

    with app.app_context():
        classify_user_transactions(test_user)
        result = compute_income(test_user, 2026)

    assert result['business_income'] == 1500.00
    assert result['excluded'][TRANSFER]['amount'] == 3000.00
    assert result['excluded'][PAYROLL]['amount'] == 4000.00
    assert result['excluded'][REFUND]['amount'] == 60.00


def test_low_confidence_income_is_surfaced_for_review(app, test_user):
    conn = _connection(app, test_user)
    _txn(app, test_user, conn, 'STRIPE TRANSFER', -1000.00, suffix='a')
    _txn(app, test_user, conn, 'DEPOSIT 9931', -7500.00, suffix='b')

    with app.app_context():
        classify_user_transactions(test_user)
        result = compute_income(test_user, 2026)

    assert result['business_income'] == 8500.00
    # The unexplained one is counted, and flagged as the reason the number
    # could still move.
    assert result['needs_review_count'] == 1
    assert result['needs_review_amount'] == 7500.00
    assert result['needs_review'][0]['reason']


def test_income_is_scoped_to_the_tax_year(app, test_user):
    conn = _connection(app, test_user)
    _txn(app, test_user, conn, 'STRIPE TRANSFER', -100.00, date(2026, 1, 1), suffix='a')
    _txn(app, test_user, conn, 'STRIPE TRANSFER', -200.00, date(2025, 12, 31), suffix='b')

    with app.app_context():
        classify_user_transactions(test_user)
        assert compute_income(test_user, 2026)['business_income'] == 100.00
        assert compute_income(test_user, 2025)['business_income'] == 200.00


# --- the set-aside ---------------------------------------------------------

def test_set_aside_is_income_minus_deductions_at_the_disclosed_rate(app, test_user):
    conn = _connection(app, test_user)
    _txn(app, test_user, conn, 'STRIPE TRANSFER', -10000.00)

    with app.app_context():
        db.session.add(Receipt(
            user_id=test_user, vendor_name='Adobe', amount=1000.00,
            category='Software & Subscriptions', transaction_date=date(2026, 4, 1),
        ))
        db.session.commit()
        classify_user_transactions(test_user)

        estimate = compute_tax_estimate(test_user, 2026)

    assert estimate['business_income'] == 10000.00
    assert estimate['potential_deductions'] == 1000.00
    assert estimate['estimated_net_profit'] == 9000.00
    assert estimate['estimated_set_aside'] == 2700.00      # 9000 * 0.30
    assert estimate['set_aside_rate'] == 0.30


def test_a_loss_means_nothing_to_set_aside(app, test_user):
    """Never ask someone to reserve money against negative profit."""
    conn = _connection(app, test_user)
    _txn(app, test_user, conn, 'STRIPE TRANSFER', -500.00)

    with app.app_context():
        db.session.add(Receipt(
            user_id=test_user, vendor_name='Laptop', amount=3000.00,
            category='Office Supplies', transaction_date=date(2026, 4, 1),
        ))
        db.session.commit()
        classify_user_transactions(test_user)

        estimate = compute_tax_estimate(test_user, 2026)

    assert estimate['estimated_net_profit'] == -2500.00
    assert estimate['estimated_set_aside'] == 0.0


def test_the_estimate_shows_what_is_still_uncertain(app, test_user):
    conn = _connection(app, test_user)
    _txn(app, test_user, conn, 'DEPOSIT 2211', -4000.00)

    with app.app_context():
        classify_user_transactions(test_user)
        estimate = compute_tax_estimate(test_user, 2026)

    assert estimate['income_needs_review_count'] == 1
    assert estimate['income_needs_review_amount'] == 4000.00
    assert 'not tax advice' in estimate['disclaimer'].lower()


# --- deadlines -------------------------------------------------------------

@pytest.mark.parametrize('today,expected_due,expected_quarter', [
    (date(2026, 9, 2), '2026-09-15', 3),
    (date(2026, 9, 16), '2027-01-15', 4),
    (date(2026, 1, 2), '2026-01-15', 4),
    (date(2026, 4, 16), '2026-06-15', 2),
    (date(2026, 12, 20), '2027-01-15', 4),
])
def test_the_next_deadline_is_right_all_year(today, expected_due, expected_quarter):
    """Q4 is paid in January of the following year -- the one every
    first-time filer misses, and the one a naive implementation gets wrong
    every December."""
    due = next_payment_due(today=today)
    assert due['due_date'] == expected_due
    assert due['quarter'] == expected_quarter
    assert due['days_away'] >= 0


def test_a_platform_payout_is_income_even_though_it_says_transfer():
    """Regression guard on the worst bug this module could have.

    Stripe pays out as "STRIPE TRANSFER" and PayPal as "PAYPAL TRANSFER". If
    the generic word "transfer" wins, a freelancer's entire income silently
    disappears from the tax estimate and the set-aside reads zero -- a wrong
    answer that looks completely reasonable.
    """
    for name in ('STRIPE TRANSFER', 'PAYPAL TRANSFER', 'WISE TRANSFER',
                 'Payoneer transfer to bank'):
        flow, _confidence, reason = classify_flow(Txn(name, -3200.00))
        assert flow == INCOME, f'{name} must count as income'
        assert 'platform payment' in reason


def test_a_platform_payout_is_income_even_when_an_amount_coincides():
    """A payout that happens to equal a withdrawal is still a payout."""
    flow, _c, _r = classify_flow(
        Txn('STRIPE TRANSFER', -2500.00), counterpart_amounts=[2500.00]
    )
    assert flow == INCOME
