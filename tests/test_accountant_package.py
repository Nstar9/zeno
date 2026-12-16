"""The year-end accountant package.

An accountant preparing a Schedule C needs the top line, the line-by-line
totals, and an honest list of what is not settled. The failure mode this
guards against is a workbook that looks complete while quietly omitting the
income, or hiding the fact that half the receipts had not been read yet.
"""

from datetime import date, datetime
from io import BytesIO

import pytest
from openpyxl import load_workbook

from models import db, BankConnection, BankTransaction, Receipt, User
from utils.accountant_package import build_accountant_package
from utils.crypto import encrypt_token
from utils.income import classify_user_transactions


@pytest.fixture
def book(app, test_user):
    """A realistic year: income, transfers, expenses, and loose ends."""
    with app.app_context():
        user = db.session.get(User, test_user)
        conn = BankConnection(
            user_id=test_user, external_item_id=f'i-{test_user}',
            access_token_encrypted=encrypt_token('t'), institution_name='Bank',
        )
        db.session.add(conn)
        db.session.commit()

        for i, (name, amount, when) in enumerate([
            ('STRIPE TRANSFER', -8000.00, date(2026, 3, 1)),
            ('UPWORK PAYMENT', -2000.00, date(2026, 5, 1)),
            ('ONLINE BANKING TRANSFER FROM SAV', -5000.00, date(2026, 4, 1)),
            ('GUSTO PAY', -3000.00, date(2026, 2, 1)),
            ('DEPOSIT 771', -1500.00, date(2026, 8, 1)),
            ('UNMATCHED VENDOR', 240.00, date(2026, 7, 1)),
        ]):
            db.session.add(BankTransaction(
                user_id=test_user, connection_id=conn.id,
                external_transaction_id=f't{i}', name=name, amount=amount, date=when,
            ))

        db.session.add(Receipt(
            user_id=test_user, vendor_name='Adobe', amount=600.00,
            category='Software & Subscriptions', transaction_date=date(2026, 3, 2),
            is_verified=True, processing_status=Receipt.STATUS_COMPLETE,
            image_url=f'{test_user}/a.jpg',
        ))
        db.session.add(Receipt(
            user_id=test_user, vendor_name='Client dinner', amount=200.00,
            category='Meals & Entertainment', transaction_date=date(2026, 6, 2),
            is_verified=True, processing_status=Receipt.STATUS_COMPLETE,
            image_url=f'{test_user}/b.jpg',
        ))
        db.session.add(Receipt(
            user_id=test_user, transaction_date=date(2026, 7, 4),
            processing_status=Receipt.STATUS_PENDING, image_url=f'{test_user}/c.jpg',
        ))
        db.session.commit()
        classify_user_transactions(test_user)

        return load_workbook(build_accountant_package(user, 2026))


def cells(ws):
    return [str(c.value) for row in ws.iter_rows() for c in row if c.value is not None]


def test_the_workbook_has_the_sheets_an_accountant_needs(book):
    assert book.sheetnames == ['Summary', 'Income', 'Excluded', 'Expenses', 'Needs attention']


def test_the_summary_leads_with_the_top_line(book):
    """An expense-only export tells an accountant nothing about income."""
    ws = book['Summary']
    values = {ws.cell(row=r, column=1).value: ws.cell(row=r, column=2).value
              for r in range(1, 15)}
    # 8000 Stripe + 2000 Upwork + 1500 unclassified. The unclassified deposit
    # counts, at low confidence, and appears on "Needs attention" -- the
    # summary is never quietly different from the review queue.
    assert values['Gross business income'] == 11500.00
    assert values['Deductible expenses'] == 700.00           # 600 + 200 * 0.5
    assert values['Net profit or loss'] == 10800.00


def test_expenses_are_totalled_by_the_line_they_are_filed_on(book):
    """Accountants file by line. Handing them our category names makes them
    redo the mapping we already did."""
    text = cells(book['Summary'])
    assert 'Schedule C line' in text
    assert '27a' in text        # software -> other expenses
    assert '24b' in text        # meals
    assert 'Meals (50% limit)' in text


def test_income_rows_carry_their_provenance(book):
    """Where a number came from is part of the number."""
    ws = book['Income']
    header = [c.value for c in ws[4]]
    assert header == ['Date', 'Description', 'Amount', 'Classified by', 'Why']
    text = cells(ws)
    assert 'STRIPE TRANSFER' in text
    assert 'UPWORK PAYMENT' in text
    assert any('platform payment' in t for t in text)


def test_excluded_money_is_shown_not_hidden(book):
    """A customer or accountant who cannot see why income looks low assumes
    the product is broken."""
    text = cells(book['Excluded'])
    assert 'ONLINE BANKING TRANSFER FROM SAV' in text
    assert 'GUSTO PAY' in text
    assert 'transfer' in text and 'payroll' in text


def test_the_expense_ledger_says_whether_a_document_exists(book):
    """The first thing an auditor asks."""
    ws = book['Expenses']
    header = [c.value for c in ws[3]]
    assert 'Receipt' in header and 'Confirmed' in header and 'Schedule C line' in header


def test_unsettled_items_are_listed_with_their_consequence(book):
    """An accountant who cannot see the gaps assumes there are none."""
    text = ' '.join(cells(book['Needs attention']))
    assert 'Unclassified deposit' in text
    assert 'income is overstated' in text
    assert 'Receipt not read' in text
    assert 'deductions are understated' in text
    assert 'Charge with no receipt' in text


def test_a_clean_year_says_so(app, test_user):
    """The empty state has to be designed too."""
    with app.app_context():
        user = db.session.get(User, test_user)
        ws = load_workbook(build_accountant_package(user, 2026))['Needs attention']
        assert 'Nothing outstanding' in ' '.join(cells(ws))


def test_every_estimate_carries_its_disclaimer(book):
    text = ' '.join(cells(book['Summary'])).lower()
    assert 'not tax advice' in text
    assert 'qualified tax professional' in text
