"""TDS: tax a customer's clients already paid on their behalf.

In India a business paying a professional or contractor withholds tax at
source -- 10% under section 194J, 1-2% under 194C -- and deposits it with the
government against the payee's PAN. Two consequences for the estimate:

  * **Bank deposits are net.** A ₹1,00,000 invoice arrives as ₹90,000. The
    presumptive schemes work on gross receipts, so income has to be grossed
    back up by the TDS before the scheme is applied.
  * **The credit is real money.** Whatever was withheld counts against the
    year's tax. Without it the set-aside overstates what is owed -- for many
    consultants, by most of it.

The record of what was withheld is Form 26AS (and the AIS), which the customer
downloads from the income-tax portal. Zeno reads the text or CSV export; a
customer can also type in a single deductor's figures by hand. Every import is
idempotent: the same certificate imported twice is one credit, not two.
"""

import hashlib
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

SOURCE_MANUAL = 'manual'
SOURCE_FORM26AS = 'form26as'
# Inferred from an invoice paid short by a TDS rate (utils/invoices). Shown
# as expected until a 26AS import confirms it, when the row becomes 26AS's.
SOURCE_EXPECTED = 'invoice'

TAN = re.compile(r'^[A-Z]{4}[0-9]{5}[A-Z]$')
SECTION = re.compile(r'^(19[2-6][A-Z]{0,2}|194[A-Z]{1,2}|206C[A-Z]?)$')
#: Rows are broken on whatever the export used: TRACES writes carets in the
#: text file, commas in the CSV, and tabs when copied out of a spreadsheet.
SPLIT = re.compile(r'[\^,\t|]')
DATE_FORMATS = ('%d-%b-%Y', '%d/%m/%Y', '%d-%m-%Y', '%Y-%m-%d', '%d %b %Y')

MAX_ROWS = 5000


class TdsError(Exception):
    """A credit that cannot be recorded. Message is safe to show the customer."""


def _amount(text):
    cleaned = re.sub(r'[^\d.\-]', '', str(text or ''))
    if not cleaned or cleaned in ('-', '.'):
        return None
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return None
    return value if value.is_finite() and value >= 0 else None


def _date(text):
    text = str(text or '').strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def parse_form26as(content):
    """Rows of (deductor, TAN, section, date, amount paid, TDS) from a 26AS export.

    Tolerant by design: the file's shape has changed over the years, and a
    customer cannot be asked to fix it. A line that names a TAN sets the
    current deductor; a line that carries a section and two amounts is a
    transaction under that deductor. Everything else is ignored.
    """
    if isinstance(content, bytes):
        for encoding in ('utf-8-sig', 'utf-8', 'cp1252', 'latin-1'):
            try:
                content = content.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise TdsError('Could not read this file as text.')

    if content.lstrip().startswith('%PDF'):
        raise TdsError('This is the PDF. Download Form 26AS as "Text" or "CSV" from TRACES instead.')

    rows, deductor, tan = [], None, None
    for raw in content.splitlines()[:MAX_ROWS * 4]:
        cells = [c.strip().strip('"') for c in SPLIT.split(raw)]
        cells = [c for c in cells if c != '']
        if not cells:
            continue

        tans = [c for c in cells if TAN.match(c.upper())]
        if tans:
            tan = tans[0].upper()
            # The deductor's name is the longest non-numeric cell beside it.
            names = [c for c in cells if not TAN.match(c.upper()) and _amount(c) is None
                     and not SECTION.match(c.upper()) and len(c) > 2 and not c.lower().startswith('sr')]
            deductor = max(names, key=len)[:255] if names else tan
            if not any(SECTION.match(c.upper()) for c in cells):
                continue

        sections = [c.upper() for c in cells if SECTION.match(c.upper())]
        if not sections:
            continue
        amounts = [a for a in (_amount(c) for c in cells if not SECTION.match(c.upper())) if a is not None]
        # The serial number, if present, is a small integer before the section.
        # 26AS orders the money as: amount paid or credited, tax deducted, TDS
        # deposited. Two amounts are enough; the deposited figure is the last.
        money = [a for a in amounts if a >= 1 or a == 0][-3:] if len(amounts) >= 2 else []
        if len(money) < 2:
            continue
        when = next((d for d in (_date(c) for c in cells) if d), None)
        paid, deducted = money[0], money[1]
        if deducted > paid:
            # Columns in the other order, or a serial number crept in.
            paid, deducted = max(money[:2]), min(money[:2])
        rows.append({
            'deductor_name': deductor or 'Unknown deductor',
            'deductor_tan': tan,
            'section': sections[0],
            'transaction_date': when,
            'amount_paid': paid,
            'tds_deducted': deducted,
        })
        if len(rows) >= MAX_ROWS:
            break

    if not rows:
        raise TdsError(
            'No TDS entries found. Zeno reads the Text or CSV version of Form 26AS from TRACES; '
            'each entry needs a section (like 194J), an amount paid and the tax deducted.'
        )
    return rows


def _fingerprint(user_id, row):
    key = '|'.join(str(v) for v in (
        user_id, row.get('deductor_tan'), row.get('section'), row.get('transaction_date'),
        row.get('amount_paid'), row.get('tds_deducted'),
    ))
    return hashlib.sha256(key.encode()).hexdigest()


def _year_for(when, fallback_year):
    from utils.tax import tax_year_for

    return tax_year_for('IN', when) if when else fallback_year


def import_form26as(user, content, year):
    """Record every entry in a 26AS export. Returns counts. Idempotent."""
    from models import db, TdsCredit

    rows = parse_form26as(content)
    existing = {
        c.fingerprint for c in TdsCredit.query.filter_by(user_id=user.id).all() if c.fingerprint
    }
    added, skipped, years = 0, 0, set()
    expected = [c for c in TdsCredit.query.filter_by(user_id=user.id, source=SOURCE_EXPECTED).all()]
    for row in rows:
        fingerprint = _fingerprint(user.id, row)
        if fingerprint in existing:
            skipped += 1
            continue
        credit_year = _year_for(row['transaction_date'], year)
        # An entry that confirms a credit Zeno expected from an invoice takes
        # that row over rather than sitting beside it -- otherwise the same
        # tax would count twice.
        confirmed = _expected_for(expected, row, credit_year)
        if confirmed is not None:
            confirmed.source = SOURCE_FORM26AS
            confirmed.fingerprint = fingerprint
            confirmed.deductor_name = row['deductor_name']
            confirmed.deductor_tan = row['deductor_tan']
            confirmed.section = row['section']
            confirmed.transaction_date = row['transaction_date']
            confirmed.amount_paid = row['amount_paid']
            confirmed.tds_deducted = row['tds_deducted']
            expected.remove(confirmed)
            existing.add(fingerprint)
            added += 1
            years.add(credit_year)
            continue
        db.session.add(TdsCredit(
            user_id=user.id, tax_year=credit_year, source=SOURCE_FORM26AS, fingerprint=fingerprint,
            deductor_name=row['deductor_name'], deductor_tan=row['deductor_tan'], section=row['section'],
            transaction_date=row['transaction_date'], amount_paid=row['amount_paid'],
            tds_deducted=row['tds_deducted'],
        ))
        existing.add(fingerprint)
        added += 1
        years.add(credit_year)
    db.session.commit()
    return {'added': added, 'already_recorded': skipped, 'years': sorted(years)}


def _expected_for(expected, row, year):
    """The expected credit a 26AS entry confirms, if any: same year, same tax."""
    from decimal import Decimal

    target = Decimal(str(row['tds_deducted']))
    for credit in expected:
        if credit.tax_year != year:
            continue
        if abs(Decimal(str(credit.tds_deducted)) - target) > Decimal('1'):
            continue
        return credit
    return None


def expect_credit(payment, invoice):
    """Record the tax a client withheld from an invoice payment as an expected credit."""
    from models import db, TdsCredit
    from utils.tax import jurisdiction_for, tax_year_for

    if jurisdiction_for(invoice.user_id) != 'IN' or float(payment.tds_withheld or 0) <= 0:
        return None
    fingerprint = f'invoice-payment:{payment.id}'
    if TdsCredit.query.filter_by(fingerprint=fingerprint).first():
        return None
    credit = TdsCredit(
        user_id=invoice.user_id, tax_year=tax_year_for('IN', payment.paid_on), source=SOURCE_EXPECTED,
        fingerprint=fingerprint, deductor_name=invoice.customer.name, section=None,
        transaction_date=payment.paid_on,
        amount_paid=payment.amount + payment.tds_withheld, tds_deducted=payment.tds_withheld,
    )
    db.session.add(credit)
    return credit


def withdraw_expected(payment):
    from models import db, TdsCredit

    credit = TdsCredit.query.filter_by(fingerprint=f'invoice-payment:{payment.id}', source=SOURCE_EXPECTED).first()
    if credit is not None:
        db.session.delete(credit)


def add_manual_credit(user, year, deductor_name, tds_deducted, amount_paid=None, section=None):
    from models import db, TdsCredit

    name = ' '.join(str(deductor_name or '').split())[:255]
    if len(name) < 2:
        raise TdsError('Say who deducted the tax — the client or platform that paid you.')
    deducted = _amount(tds_deducted)
    if deducted is None or deducted <= 0:
        raise TdsError('Enter the TDS amount as a number, like 10000.')
    paid = _amount(amount_paid) if amount_paid not in (None, '') else None
    if paid is not None and paid < deducted:
        raise TdsError('The amount paid cannot be less than the tax deducted from it.')
    section = str(section or '').strip().upper() or None
    if section and not SECTION.match(section):
        raise TdsError('That is not a TDS section. It looks like 194J or 194C.')
    try:
        year = int(year)
    except (TypeError, ValueError):
        raise TdsError('Choose the year.')

    credit = TdsCredit(user_id=user.id, tax_year=year, source=SOURCE_MANUAL, deductor_name=name,
                       section=section, amount_paid=paid, tds_deducted=deducted)
    db.session.add(credit)
    db.session.commit()
    return credit


def remove_credit(user, credit_id):
    import uuid

    from models import db, TdsCredit

    try:
        credit = db.session.get(TdsCredit, uuid.UUID(str(credit_id)))
    except (ValueError, TypeError):
        credit = None
    if credit is None or credit.user_id != user.id:
        return False
    db.session.delete(credit)
    db.session.commit()
    return True


def credits_for(user_id, year):
    """What was withheld in a tax year: the total, and each entry."""
    from models import TdsCredit

    rows = TdsCredit.query.filter_by(user_id=user_id, tax_year=year).order_by(
        TdsCredit.transaction_date.asc().nullslast(), TdsCredit.created_at.asc()
    ).all()
    return {
        'year': year,
        'total': round(sum(float(r.tds_deducted) for r in rows), 2),
        # Inferred from invoices paid net of tax; not yet on Form 26AS.
        'expected': round(sum(float(r.tds_deducted) for r in rows if r.source == SOURCE_EXPECTED), 2),
        'amount_paid': round(sum(float(r.amount_paid) for r in rows if r.amount_paid is not None), 2),
        'entries': [r.to_dict() for r in rows],
    }
