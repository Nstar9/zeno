"""Reading a bank statement file.

Every bank on earth exports CSV, and every one of them does it differently:
preamble rows before the header, a dozen names for the same column, separate
debit and credit columns or one signed column, and dates in whichever order
the country writes them.

Two of those are dangerous rather than merely annoying, and this module
refuses to guess at either:

**Date order.** `03/04/2026` is 3 April in most of the world and 4 March in
the United States. Guessing wrong moves a transaction into a different month
and, four times a year, into a different tax quarter -- which is a wrong
number on a page that tells someone what to pay. We infer the order from the
data when the data can prove it, and raise rather than guess when it cannot.

**Sign convention.** Zeno uses Plaid's: positive means money leaving the
account. Most bank exports use the opposite. Getting this backwards turns
every expense into income and roughly doubles a customer's tax estimate.

Every assumption the parser makes is returned alongside the rows so it can be
shown to the customer rather than buried.
"""

import csv
import hashlib
import io
import re
from dataclasses import dataclass, field
from datetime import datetime

from utils.bank_providers.base import BankProviderError, NormalizedTransaction

#: Header keywords -> the role we need. Lowercased substring matches, ordered
#: so that a more specific role wins (a "debit amount" column is a debit
#: column, not a generic amount column).
COLUMN_HINTS = (
    # A single amount column with a "Dr / Cr" column beside it (Kotak, many
    # Indian banks). Checked first, or "Dr / Cr" would read as a debit column.
    ('direction', ('dr cr', 'cr dr', 'debit credit', 'credit debit', 'transaction type', 'type')),
    ('debit', ('debit', 'withdrawal', 'withdrawn', 'money out', 'paid out', 'dr')),
    ('credit', ('credit', 'deposit', 'money in', 'paid in', 'cr')),
    ('date', ('transaction date', 'posting date', 'value date', 'txn date', 'tran date', 'date', 'posted')),
    ('description', ('description', 'narrative', 'narration', 'remarks', 'details', 'particulars',
                     'transaction', 'memo', 'reference', 'payee', 'name')),
    ('amount', ('amount', 'value', 'sum')),
    ('currency', ('currency', 'ccy')),
    ('balance', ('balance',)),
)

DATE_FORMATS = (
    ('%Y-%m-%d', 'YYYY-MM-DD'),
    ('%d/%m/%Y', 'DD/MM/YYYY'),
    ('%m/%d/%Y', 'MM/DD/YYYY'),
    ('%d-%m-%Y', 'DD-MM-YYYY'),
    ('%m-%d-%Y', 'MM-DD-YYYY'),
    ('%d/%m/%y', 'DD/MM/YY'),
    ('%m/%d/%y', 'MM/DD/YY'),
    ('%d %b %Y', 'DD Mon YYYY'),
    ('%d %B %Y', 'DD Month YYYY'),
    ('%b %d, %Y', 'Mon DD, YYYY'),
    ('%Y/%m/%d', 'YYYY/MM/DD'),
)

#: Formats that mean different dates for the same string. Disambiguating
#: these is the whole reason this parser is careful.
AMBIGUOUS_PAIRS = (('%d/%m/%Y', '%m/%d/%Y'), ('%d-%m-%Y', '%m-%d-%Y'),
                   ('%d/%m/%y', '%m/%d/%y'))

MAX_ROWS = 20000

#: What Indian bank narrations are made of, apart from the payee:
#: rails, directions, reference words, and bank codes.
_NARRATION_NOISE = {
    'UPI', 'NEFT', 'IMPS', 'RTGS', 'ACH', 'ECS', 'NACH', 'POS', 'ATM', 'ATW', 'DR', 'CR', 'D', 'C',
    'P2A', 'P2M', 'REF', 'PAYMENT', 'PAYMENTS', 'BIL', 'BILLPAY', 'INB', 'MB', 'TPT', 'FT',
    'MMT', 'INF', 'OTHPG', 'ME', 'DC', 'CC', 'VPS', 'IB', 'NET', 'BANKING', 'INTERNET', 'TO', 'BY',
    'FROM', 'TRANSFER', 'TRF', 'TXN', 'TRANSACTION', 'CHQ', 'CHEQUE', 'CLG', 'DEP', 'DEPOSIT',
    'WDL', 'WITHDRAWAL', 'CARD', 'DEBIT', 'CREDIT', 'ONLINE', 'PURCHASE', 'ECOM', 'AUTOPAY',
    'MANDATE', 'OTHER', 'NA', 'NULL', 'PAID', 'VIA', 'ICICI', 'HDFC', 'SBI', 'AXIS', 'KOTAK', 'YES',
    'BANK', 'ICIC', 'SBIN', 'UTIB', 'KKBK', 'YESB', 'PYTM', 'PUNB', 'BARB', 'IDFB', 'INDB', 'CNRB',
    'UBIN', 'IBKL', 'FDRL', 'RATN', 'AUBL', 'BKID', 'IOBA', 'CBIN', 'MAHB', 'UCBA', 'PSIB',
    'OKICICI', 'OKHDFCBANK', 'OKSBI', 'OKAXIS', 'YBL', 'IBL', 'AXL', 'APL', 'PAYTM', 'PHONEPE',
    'GPAY', 'GOOGLEPAY', 'BHIM', 'AMAZONPAY',
}
_IFSC = re.compile(r'^[A-Z]{4}0[A-Z0-9]{6}$')
_MASKED_CARD = re.compile(r'\b\d{4,6}[X*]{4,10}\d{2,4}\b', re.I)
_INDIAN_RAIL = re.compile(r'\b(UPI|NEFT|IMPS|RTGS|ACH|NACH|ECS|POS|ATW|ATM|TPT|INB|MMT)\b|@', re.I)


def payee_from_narration(text):
    """The counterparty in an Indian bank narration, or None.

    "UPI-SWIGGY-swiggy@icici-ICIC0DC0099-123456789012-Food" is a payment to
    Swiggy; everything else in it is the rail, the VPA, an IFSC and a
    reference. Banks compose these differently but from the same parts, so
    the parts that are never the payee are removed and the first thing left
    that looks like a name is the answer. Only applied to narrations that
    carry Indian payment rails; anything else is left as the bank wrote it.
    """
    if not text or not _INDIAN_RAIL.search(text):
        return None
    cleaned = _MASKED_CARD.sub(' ', text)
    parts = re.split(r'[/|*\-\\]+|\s{2,}', cleaned)
    if len(parts) == 1:
        parts = cleaned.split()
    for part in parts:
        token = part.strip(' .:,')
        if not token or '@' in token or _IFSC.match(token.upper()):
            continue
        if re.fullmatch(r'[\d\s.]+', token) or re.fullmatch(r'[A-Z]?\d{6,}', token.upper()):
            continue
        # A single run of letters and digits is a code -- an ATM id, a
        # terminal, a reference -- not a name.
        if re.fullmatch(r'[A-Za-z0-9]{1,16}', token) and re.search(r'\d', token) and re.search(r'[A-Za-z]', token):
            continue
        words = [w for w in re.split(r'\s+', token) if w]
        kept = [w for w in words if w.upper().strip('.') not in _NARRATION_NOISE
                and not re.fullmatch(r'\d+', w)]
        if not kept or sum(len(w) for w in kept) < 3:
            continue
        name = ' '.join(kept)
        if re.search(r'[A-Za-z]{3}', name):
            return name[:255]
    return None


@dataclass
class StatementParseResult:
    transactions: list
    assumptions: list = field(default_factory=list)
    skipped_rows: int = 0
    date_format_label: str = ''


def _norm(value):
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z ]', ' ', (value or '').strip().lower())).strip()


def _role_for(header):
    cleaned = _norm(header)
    if not cleaned:
        return None
    for role, keywords in COLUMN_HINTS:
        for keyword in keywords:
            # Whole-word match so "credit card" does not become a credit
            # column and "balance" never becomes "amount".
            if re.search(rf'(^|\s){re.escape(keyword)}($|\s)', cleaned):
                return role
    return None


def _find_header(rows):
    """The header is the earliest row that names both a date and a money column.

    Banks often put an account summary above the table; taking row zero on
    faith would parse that preamble as data.
    """
    for index, row in enumerate(rows[:25]):
        roles = {_role_for(cell) for cell in row}
        roles.discard(None)
        if 'date' in roles and ({'amount', 'debit', 'credit'} & roles):
            return index, row
    raise BankProviderError(
        'Could not find a header row with a date column and an amount column. '
        'Export the statement as CSV with column headings and try again.'
    )


def _parse_amount(value):
    """Accept 1,234.56 · (1,234.56) · -1234.56 · $1 234,56 · 1.234,56"""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None

    negative = text.startswith('(') and text.endswith(')')
    text = text.strip('()')
    text = re.sub(r'[^\d,.\-+]', '', text)      # drop currency symbols and spaces
    if not text or text in ('-', '+', '.', ','):
        return None

    # European "1.234,56" vs Anglo "1,234.56": whichever separator comes last
    # is the decimal point.
    if ',' in text and '.' in text:
        if text.rfind(',') > text.rfind('.'):
            text = text.replace('.', '').replace(',', '.')
        else:
            text = text.replace(',', '')
    elif ',' in text:
        # A lone comma is a decimal separator only when it looks like one.
        text = text.replace(',', '.') if re.search(r',\d{1,2}$', text) else text.replace(',', '')

    try:
        amount = float(text)
    except ValueError:
        return None
    return -amount if negative else amount


def _detect_date_format(samples, override=None, day_first=None):
    """Work out how this file writes dates, or refuse.

    Returns (strptime format, human label). Raises when the column is
    genuinely ambiguous, because a wrong guess is a wrong tax quarter --
    unless the caller knows the country the statement is from, in which
    case that settles it (`day_first`).
    """
    if override:
        for fmt, label in DATE_FORMATS:
            if label.upper() == override.upper() or fmt == override:
                return fmt, label
        raise BankProviderError(f'Unknown date format: {override!r}')

    # A format has to explain nearly every date, not every single one. Real
    # statements carry the odd broken row -- a footer, a pending placeholder,
    # a manual annotation -- and requiring 100% means one bad line makes an
    # entire year of transactions unreadable.
    usable = [v for v in samples if str(v).strip()]
    if not usable:
        raise BankProviderError('No dates found in the date column.')
    threshold = max(1, int(len(usable) * 0.9))

    workable = []
    for fmt, label in DATE_FORMATS:
        matches = sum(1 for value in usable if _try_date(value, fmt))
        if matches >= threshold:
            workable.append((fmt, label))

    if not workable:
        raise BankProviderError(
            'Could not read the dates in this file. Supported formats include '
            'YYYY-MM-DD, DD/MM/YYYY and MM/DD/YYYY.'
        )
    if len(workable) == 1:
        return workable[0]

    # More than one format fits. If the candidates disagree about what the
    # dates mean, the data must settle it -- a day above 12 proves the order.
    fmts = {fmt for fmt, _ in workable}
    for first, second in AMBIGUOUS_PAIRS:
        if {first, second} <= fmts:
            resolved = _resolve_ambiguity(usable, first, second)
            if resolved:
                return resolved
            if day_first is not None:
                # The data cannot tell, but the country can: nearly every
                # bank outside the US writes the day first.
                chosen = first if day_first else second
                return chosen, dict(DATE_FORMATS)[chosen]
            raise BankProviderError(
                'Every date in this file could be read as either day/month or '
                'month/day, so Zeno cannot tell which your bank used. Re-export '
                'with ISO dates (YYYY-MM-DD), or tell Zeno the format.'
            )
    return workable[0]


def _resolve_ambiguity(samples, first, second):
    """A value that only parses one way settles the whole column."""
    for value in samples:
        ok_first = _try_date(value, first)
        ok_second = _try_date(value, second)
        if ok_first and not ok_second:
            return first, dict(DATE_FORMATS)[first]
        if ok_second and not ok_first:
            return second, dict(DATE_FORMATS)[second]
    return None


def _try_date(value, fmt):
    try:
        datetime.strptime(str(value).strip(), fmt)
        return True
    except (ValueError, TypeError):
        return False


def parse_statement(content, date_format=None, source_id='', currency='USD', day_first=None):
    """Turn a CSV bank statement into normalised transactions.

    `currency` is used when the file has no currency column, which is nearly
    always; `day_first` says how the statement's country writes dates when
    the dates themselves cannot prove it.
    """
    if isinstance(content, bytes):
        # Bank exports are frequently Windows-encoded; utf-8-sig also strips
        # the BOM Excel adds, which would otherwise corrupt the first header.
        for encoding in ('utf-8-sig', 'utf-8', 'cp1252', 'latin-1'):
            try:
                content = content.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise BankProviderError('Could not read this file as text.')

    try:
        dialect = csv.Sniffer().sniff(content[:4096], delimiters=',;\t|')
    except csv.Error:
        dialect = csv.excel
    rows = [r for r in csv.reader(io.StringIO(content), dialect) if any(c.strip() for c in r)]
    if not rows:
        raise BankProviderError('That file is empty.')

    header_index, header = _find_header(rows)
    columns = {}
    for position, cell in enumerate(header):
        role = _role_for(cell)
        if role and role not in columns:
            columns[role] = position

    body = rows[header_index + 1:][:MAX_ROWS]
    if not body:
        raise BankProviderError('That file has headings but no transactions.')

    assumptions = []
    date_col = columns['date']
    samples = [r[date_col] for r in body if len(r) > date_col and r[date_col].strip()][:200]
    fmt, label = _detect_date_format(samples, date_format, day_first)
    if label != 'YYYY-MM-DD':
        assumptions.append(f'Dates read as {label}.')

    has_pair = 'debit' in columns and 'credit' in columns
    has_direction = 'direction' in columns and 'amount' in columns and not has_pair
    if has_pair:
        assumptions.append('Debit column treated as money out, credit as money in.')
    elif has_direction:
        assumptions.append('The Dr/Cr column says which way each amount went.')
    else:
        # Bank exports almost universally write withdrawals as negative, which
        # is the opposite of Zeno's convention, so the sign is flipped. Stated
        # rather than assumed silently, because getting it backwards turns
        # every expense into income.
        assumptions.append(
            'Single amount column: negative amounts treated as money out.'
        )

    if 'currency' not in columns:
        assumptions.append(f'Amounts taken to be in {currency}.')

    transactions, skipped = [], 0
    for position, row in enumerate(body):
        txn = _row_to_transaction(row, columns, fmt, has_pair, position, source_id,
                                  currency=currency, has_direction=has_direction)
        if txn is None:
            skipped += 1
        else:
            transactions.append(txn)

    if not transactions:
        raise BankProviderError(
            'No usable transactions found. Check the file has a date column and '
            'an amount column with values.'
        )

    return StatementParseResult(
        transactions=transactions,
        assumptions=assumptions,
        skipped_rows=skipped,
        date_format_label=label,
    )


def _row_to_transaction(row, columns, fmt, has_pair, position, source_id, currency='USD',
                        has_direction=False):
    def cell(role):
        index = columns.get(role)
        if index is None or index >= len(row):
            return ''
        return (row[index] or '').strip()

    raw_date = cell('date')
    if not raw_date:
        return None
    try:
        when = datetime.strptime(raw_date, fmt).date()
    except ValueError:
        return None

    if has_pair:
        debit = _parse_amount(cell('debit')) or 0.0
        credit = _parse_amount(cell('credit')) or 0.0
        if debit == 0 and credit == 0:
            return None
        amount = abs(debit) - abs(credit)     # money out is positive
    elif has_direction:
        raw = _parse_amount(cell('amount'))
        if raw is None or raw == 0:
            return None
        direction = _norm(cell('direction'))
        if direction.startswith('cr') or direction.startswith('c ') or direction in ('c', 'credit', 'deposit'):
            amount = -abs(raw)
        else:
            amount = abs(raw)
    else:
        raw = _parse_amount(cell('amount'))
        if raw is None or raw == 0:
            return None
        amount = -raw                          # flip to Zeno's convention

    description = cell('description') or 'Transaction'

    # A stable id built from the row's own content, so re-importing the same
    # statement updates rather than duplicates. Position is included because a
    # genuine repeat -- two identical coffees on one day -- is not a duplicate.
    fingerprint = hashlib.sha256(
        f'{source_id}|{when.isoformat()}|{amount:.2f}|{description}|{position}'.encode()
    ).hexdigest()[:32]

    return NormalizedTransaction(
        external_id=f'file_{fingerprint}',
        name=description,
        merchant_name=payee_from_narration(description),
        amount=round(amount, 2),
        currency=(cell('currency') or currency or 'USD')[:3].upper(),
        date=when,
        pending=False,
    )
