"""The year-end package an accountant can actually work from.

The existing export answers "what did I spend?". An accountant preparing a
Schedule C needs more than that, and the gaps are what turn a two-hour job
into a week of emails:

  - **Income.** A return needs gross receipts. An expense-only export tells an
    accountant nothing about the top line.
  - **Line totals, not categories.** They file by Schedule C line. Handing
    them our category names makes them do the mapping we already did.
  - **What is not settled.** Receipts still being read, deposits nobody has
    classified, charges with no receipt. An accountant who cannot see the gaps
    assumes there are none, and files on numbers that were still moving.

The year is assembled once, as data (`year_in_books`), and then rendered --
as this workbook, and as the page behind a shared accountant link
(utils/accountant_shares). Two renderings of one calculation cannot disagree
about a number; two calculations eventually would.

Nothing here is a filing, and every estimate says so where it appears.
"""

from datetime import date, datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ZENO_TEAL = '0E8C80'
MONEY = '#,##0.00'

_title = Font(bold=True, size=14, color='0C1E20')
_header = Font(bold=True, size=10, color='FFFFFF')
_bold = Font(bold=True)
_muted = Font(size=9, color='808080')
_fill = PatternFill('solid', fgColor=ZENO_TEAL)
_thin = Side(style='thin', color='DDDDDD')
_box = Border(left=_thin, right=_thin, top=_thin, bottom=_thin)

UNREAD_STATUSES = ('pending', 'processing', 'failed')


def year_in_books(user, year, jurisdiction=None):
    """One tax year of a business's books, as plain data."""
    from models import BankTransaction, Receipt
    from utils.income import COUNTS_AS_BUSINESS_INCOME, compute_income
    from utils.tax import (
        compute_deductions, get_jurisdiction, jurisdiction_for, rule_for_category, tax_year_bounds,
        tax_year_label,
    )

    jurisdiction = jurisdiction or jurisdiction_for(user.id)
    rules = get_jurisdiction(jurisdiction)
    deductions = compute_deductions(user.id, year, jurisdiction)
    income = compute_income(user.id, year, jurisdiction)
    start, end = tax_year_bounds(jurisdiction, year)

    # Expenses by the line they are filed on, which is what actually gets
    # transcribed onto the form.
    by_line = {}
    for entry in deductions['categories']:
        key = (entry['reporting_line'], entry['reporting_label'])
        bucket = by_line.setdefault(key, {'deductible': 0.0, 'spent': 0.0})
        bucket['deductible'] += entry['deductible']
        bucket['spent'] += entry['spent']
    lines = [
        {'line': line, 'label': label,
         'deductible': round(totals['deductible'], 2), 'spent': round(totals['spent'], 2)}
        for (line, label), totals in sorted(by_line.items())
    ]

    inflows = BankTransaction.query.filter(
        BankTransaction.user_id == user.id,
        BankTransaction.date >= start,
        BankTransaction.date <= end,
        BankTransaction.amount < 0,
    ).order_by(BankTransaction.date).all()

    income_rows, excluded_rows = [], []
    for txn in inflows:
        flow = txn.flow_type or 'income'
        row = {
            'date': txn.date.isoformat() if txn.date else '',
            'description': txn.merchant_name or txn.name,
            'amount': abs(float(txn.amount or 0)),
            'why': txn.flow_reason or '',
        }
        if flow in COUNTS_AS_BUSINESS_INCOME:
            income_rows.append({**row, 'classified_by': 'You' if txn.flow_source == 'user' else 'Zeno'})
        else:
            excluded_rows.append({**row, 'treated_as': flow})

    receipts = Receipt.query.filter(
        Receipt.user_id == user.id,
        Receipt.is_deleted.is_(False),
        Receipt.transaction_date >= start,
        Receipt.transaction_date <= end,
    ).order_by(Receipt.transaction_date).all()

    expenses = []
    for receipt in receipts:
        rule = rule_for_category(receipt.category, jurisdiction)
        amount = float(receipt.amount or 0)
        expenses.append({
            'date': receipt.transaction_date.isoformat() if receipt.transaction_date else '',
            'vendor': receipt.vendor_name or '',
            'amount': amount,
            'currency': receipt.currency or 'USD',
            'category': receipt.category or 'Other',
            'line': rule['line'],
            'deductible': round(amount * rule['deductible'], 2),
            # Whether a document backs this line is the first thing an auditor asks.
            'has_document': bool(receipt.image_url),
            'confirmed': bool(receipt.is_verified),
            # Internal: the storage key, for signing a short-lived link. Never
            # rendered as-is.
            'document': receipt.image_url,
        })

    needs = []
    for item in income['needs_review']:
        needs.append({'what': 'Unclassified deposit', 'item': item['name'] or 'Deposit',
                      'amount': item['amount'],
                      'why': 'Counted as income. If it is not, income is overstated.'})
    for receipt in receipts:
        if receipt.processing_status in UNREAD_STATUSES:
            needs.append({'what': 'Receipt not read',
                          'item': receipt.vendor_name or 'Receipt awaiting details',
                          'amount': float(receipt.amount or 0),
                          'why': 'Amount and category may be missing, so deductions are understated.'})

    unmatched = BankTransaction.query.filter(
        BankTransaction.user_id == user.id,
        BankTransaction.date >= start,
        BankTransaction.date <= end,
        BankTransaction.amount > 0,
        BankTransaction.match_status == 'unmatched',
    ).order_by(BankTransaction.date).all()
    for txn in unmatched:
        needs.append({'what': 'Charge with no receipt', 'item': txn.merchant_name or txn.name,
                      'amount': float(txn.amount or 0),
                      'why': 'A deductible expense may have no document behind it.'})

    return {
        'year': year,
        'year_label': tax_year_label(jurisdiction, year),
        'currency': rules['currency'],
        'rules': rules,
        'business_income': income['business_income'],
        'total_expenses': deductions['total_expenses'],
        'potential_deductions': deductions['potential_deductions'],
        'net_profit': round(income['business_income'] - deductions['potential_deductions'], 2),
        'lines': lines,
        'income': income_rows,
        'excluded': excluded_rows,
        'expenses': expenses,
        'needs_attention': needs,
    }


def _widths(ws, widths):
    for i, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width


def _head(ws, row, headers):
    for col, value in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=col, value=value)
        cell.font = _header
        cell.fill = _fill
        cell.border = _box
        cell.alignment = Alignment(horizontal='center')


def _money(ws, row, column, value, bold=False, box=False):
    cell = ws.cell(row=row, column=column, value=value)
    cell.number_format = MONEY
    if bold:
        cell.font = _bold
    if box:
        cell.border = _box
    return cell


def build_accountant_package(user, year, jurisdiction=None):
    """An .xlsx workbook for one tax year. Returns a BytesIO."""
    from io import BytesIO

    books = year_in_books(user, year, jurisdiction)
    rules = books['rules']
    wb = Workbook()

    # --- Summary -----------------------------------------------------------
    ws = wb.active
    ws.title = 'Summary'
    _widths(ws, [34, 18, 16, 46])

    ws['A1'] = f'{rules["form"]} summary — {books["year_label"]}'
    ws['A1'].font = _title
    ws['A3'] = 'Prepared for'
    ws['B3'] = user.full_name or user.email
    ws['A4'] = 'Generated'
    ws['B4'] = datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')
    ws['A5'] = 'Source'
    ws['B5'] = 'Zeno — receipts, bank transactions and categorisation'

    ws['A7'] = 'Gross business income'
    ws['A7'].font = _bold
    _money(ws, 7, 2, books['business_income'])
    ws['A8'] = 'Total expenses'
    _money(ws, 8, 2, books['total_expenses'])
    ws['A9'] = 'Deductible expenses'
    _money(ws, 9, 2, books['potential_deductions'])
    ws['C9'] = 'meals limited to 50%'
    ws['C9'].font = _muted
    ws['A10'] = 'Net profit or loss'
    ws['A10'].font = _bold
    _money(ws, 10, 2, books['net_profit'], bold=True)

    row = 12
    ws.cell(row=row, column=1, value=f'By {rules["line_label"].lower()}').font = _bold
    _head(ws, row + 1, [rules['line_label'], 'Description', 'Deductible', 'Spent'])
    row += 2
    for line in books['lines']:
        ws.cell(row=row, column=1, value=line['line']).border = _box
        ws.cell(row=row, column=2, value=line['label']).border = _box
        _money(ws, row, 3, line['deductible'], box=True)
        _money(ws, row, 4, line['spent'], box=True)
        row += 1

    row += 1
    ws.cell(row=row, column=1, value=rules['disclaimer']).font = _muted
    ws.cell(row=row, column=1).alignment = Alignment(wrap_text=True, vertical='top')
    ws.merge_cells(start_row=row, start_column=1, end_row=row + 2, end_column=4)

    # --- Income ------------------------------------------------------------
    ws = wb.create_sheet('Income')
    _widths(ws, [14, 42, 16, 18, 44])
    ws['A1'] = f'Business income — {year}'
    ws['A1'].font = _title
    ws['A2'] = 'Deposits Zeno classified as business income. Transfers, refunds and payroll are on the Excluded sheet.'
    ws['A2'].font = _muted
    _head(ws, 4, ['Date', 'Description', 'Amount', 'Classified by', 'Why'])

    row = 5
    for entry in books['income']:
        ws.cell(row=row, column=1, value=entry['date'])
        ws.cell(row=row, column=2, value=entry['description'])
        _money(ws, row, 3, entry['amount'])
        ws.cell(row=row, column=4, value=entry['classified_by'])
        ws.cell(row=row, column=5, value=entry['why'])
        row += 1

    ws.cell(row=row + 1, column=2, value='Total').font = _bold
    _money(ws, row + 1, 3, books['business_income'], bold=True)

    # --- Excluded ----------------------------------------------------------
    ws = wb.create_sheet('Excluded')
    _widths(ws, [14, 42, 16, 18, 44])
    ws['A1'] = f'Money in that is not business income — {year}'
    ws['A1'].font = _title
    ws['A2'] = 'Shown so nothing is silently missing. An accountant can move any of it back.'
    ws['A2'].font = _muted
    _head(ws, 4, ['Date', 'Description', 'Amount', 'Treated as', 'Why'])

    row = 5
    for entry in books['excluded']:
        ws.cell(row=row, column=1, value=entry['date'])
        ws.cell(row=row, column=2, value=entry['description'])
        _money(ws, row, 3, entry['amount'])
        ws.cell(row=row, column=4, value=entry['treated_as'])
        ws.cell(row=row, column=5, value=entry['why'])
        row += 1

    # --- Expenses ----------------------------------------------------------
    ws = wb.create_sheet('Expenses')
    _widths(ws, [13, 34, 14, 10, 26, 12, 14, 12, 12])
    ws['A1'] = f'Expense ledger — {year}'
    ws['A1'].font = _title
    _head(ws, 3, [
        'Date', 'Vendor', 'Amount', 'Currency', 'Category', rules['line_label'],
        'Deductible', 'Receipt', 'Confirmed',
    ])

    row = 4
    for entry in books['expenses']:
        ws.cell(row=row, column=1, value=entry['date'])
        ws.cell(row=row, column=2, value=entry['vendor'])
        _money(ws, row, 3, entry['amount'])
        ws.cell(row=row, column=4, value=entry['currency'])
        ws.cell(row=row, column=5, value=entry['category'])
        ws.cell(row=row, column=6, value=entry['line'])
        _money(ws, row, 7, entry['deductible'])
        ws.cell(row=row, column=8, value='Yes' if entry['has_document'] else 'No')
        ws.cell(row=row, column=9, value='Yes' if entry['confirmed'] else 'No')
        row += 1

    # --- Needs attention ---------------------------------------------------
    ws = wb.create_sheet('Needs attention')
    _widths(ws, [22, 44, 16, 46])
    ws['A1'] = 'Not settled yet'
    ws['A1'].font = _title
    ws['A2'] = (
        'Everything the numbers on the Summary sheet still depend on. '
        'An accountant who cannot see the gaps assumes there are none.'
    )
    ws['A2'].font = _muted
    _head(ws, 4, ['What', 'Item', 'Amount', 'Why it matters'])

    row = 5
    for entry in books['needs_attention']:
        ws.cell(row=row, column=1, value=entry['what'])
        ws.cell(row=row, column=2, value=entry['item'])
        _money(ws, row, 3, entry['amount'])
        ws.cell(row=row, column=4, value=entry['why'])
        row += 1

    if not books['needs_attention']:
        ws.cell(row=5, column=1, value='Nothing outstanding — every deposit classified and every charge matched.')

    stream = BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream
