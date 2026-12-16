"""Invoices: the income side of the books, and the deposits that pay them.

Until now Zeno inferred income from bank deposits and asked "is this money
business income?". For an independent business the invoice is the source of
that truth: it says who owes what, carries the GST, and names the client who
will withhold TDS. With invoices in the books:

  * a deposit that matches an invoice *is* income -- no question needed;
  * a deposit that is short by exactly a TDS rate is that invoice paid net of
    tax, and the withheld tax becomes an expected credit long before Form
    26AS shows it;
  * GST charged on sales is known per month, so the return figures can be
    worked out inside the same close;
  * an invoice unpaid past its due date is a fact the close can surface.

Rules that matter:

**Numbering.** An invoice gets its number when it is issued, not when it is
drafted, and numbers run in one consecutive series per tax year (what GST
asks for). The series is guarded by a row lock on the business, so two
issues at once cannot take the same number.

**Issued means frozen.** Lines, dates and the customer cannot change after
issue; only the notes and the due date can. A wrong invoice is voided (kept,
marked, never deleted) and a new one issued. A void with money against it
is refused -- that needs a credit note, which Zeno does not yet write.

**GST.** Applied only when the business is registered and the customer is
in India. Same state as the seller: CGST + SGST, half each. Another state:
IGST. The split is worked out per line and kept on the line, so the invoice
shows the numbers it was issued with even if a rule changes later.

**Matching.** A deposit is matched to an invoice automatically only when
the case is unambiguous: one open invoice fits the amount (in full, or net
of a standard TDS rate) and no other comes close. Anything less certain is
put to the customer as a question in the month's close, never guessed.

**The public link** is a bearer token in the URL fragment, hashed at rest,
and shows one invoice read-only -- the same rules as an accountant share.
"""

import hashlib
import re
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from utils.tax import GSTIN, jurisdiction_for, tax_year_for, tax_year_label

#: GST state codes: the first two characters of a GSTIN.
IN_STATES = {
    '01': 'Jammu and Kashmir', '02': 'Himachal Pradesh', '03': 'Punjab', '04': 'Chandigarh',
    '05': 'Uttarakhand', '06': 'Haryana', '07': 'Delhi', '08': 'Rajasthan', '09': 'Uttar Pradesh',
    '10': 'Bihar', '11': 'Sikkim', '12': 'Arunachal Pradesh', '13': 'Nagaland', '14': 'Manipur',
    '15': 'Mizoram', '16': 'Tripura', '17': 'Meghalaya', '18': 'Assam', '19': 'West Bengal',
    '20': 'Jharkhand', '21': 'Odisha', '22': 'Chhattisgarh', '23': 'Madhya Pradesh', '24': 'Gujarat',
    '26': 'Dadra and Nagar Haveli and Daman and Diu', '27': 'Maharashtra', '29': 'Karnataka',
    '30': 'Goa', '31': 'Lakshadweep', '32': 'Kerala', '33': 'Tamil Nadu', '34': 'Puducherry',
    '35': 'Andaman and Nicobar Islands', '36': 'Telangana', '37': 'Andhra Pradesh', '38': 'Ladakh',
    '97': 'Other Territory',
}

#: GST rates a service or goods line can carry.
GST_RATES = (Decimal('0'), Decimal('0.1'), Decimal('0.25'), Decimal('1'), Decimal('1.5'),
             Decimal('3'), Decimal('5'), Decimal('6'), Decimal('7.5'), Decimal('12'),
             Decimal('18'), Decimal('28'))

SUPPLY_INTRA = 'intra'
SUPPLY_INTER = 'inter'
SUPPLY_NONE = 'none'

#: Rates at which an Indian client commonly withholds tax from a payment,
#: with the section a deduction at that rate usually falls under. Used only
#: to *recognise* a deposit that is an invoice net of TDS; the section is a
#: guess the customer sees labelled as one until Form 26AS confirms it.
TDS_RATES = (
    (Decimal('0.10'), '194J'),   # professional fees
    (Decimal('0.05'), '194H'),   # commission
    (Decimal('0.02'), '194J'),   # technical services / contractors (company)
    (Decimal('0.01'), '194C'),   # contractors (individual)
)

#: A deposit matches an invoice outright at or above this; below, Zeno asks.
AUTO_MATCH_AT = 0.9
#: The runner-up must be this far behind for a match to count as unambiguous.
AMBIGUITY_GAP = 0.15
#: The weakest case still worth putting to the customer.
CANDIDATE_AT = 0.45
#: How far after issue a deposit can still be for the same invoice.
MATCH_WINDOW = timedelta(days=365)

MAX_LINES = 50
MAX_DESCRIPTION = 500
DEFAULT_TERMS_DAYS = 30

CENT = Decimal('0.01')

#: Words in a company name that say nothing about which company it is.
GENERIC_WORDS = {
    'PVT', 'LTD', 'LIMITED', 'PRIVATE', 'LLP', 'INC', 'LLC', 'CO', 'CORP', 'AND', 'THE', 'OF',
    'SERVICES', 'SOLUTIONS', 'TECHNOLOGIES', 'TECHNOLOGY', 'TECH', 'SYSTEMS', 'GROUP',
    'INDIA', 'GLOBAL', 'INTERNATIONAL', 'CONSULTING', 'STUDIO', 'LABS', 'DIGITAL',
}


class InvoiceError(Exception):
    """Something the customer can fix. The message is written for them."""


class InvoiceGone(InvoiceError):
    """A public link that no longer works."""


# --------------------------------------------------------------------------
# Money
# --------------------------------------------------------------------------

def _money(value, field='amount'):
    try:
        amount = Decimal(str(value).replace(',', '').strip())
    except (InvalidOperation, AttributeError, TypeError):
        raise InvoiceError(f'Enter the {field} as a number, like 1500.00.')
    if not amount.is_finite() or amount < 0 or amount >= Decimal('1000000000'):
        raise InvoiceError(f'Enter the {field} as a number, like 1500.00.')
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _quantity(value):
    try:
        qty = Decimal(str(value if value not in (None, '') else 1).replace(',', '').strip())
    except (InvalidOperation, AttributeError, TypeError):
        raise InvoiceError('Enter the quantity as a number, like 1 or 2.5.')
    if not qty.is_finite() or qty <= 0 or qty >= Decimal('1000000'):
        raise InvoiceError('Enter the quantity as a number, like 1 or 2.5.')
    return qty.quantize(Decimal('0.001'), rounding=ROUND_HALF_UP)


def _rate(value):
    if value in (None, ''):
        return Decimal('0')
    try:
        rate = Decimal(str(value).replace('%', '').strip())
    except (InvalidOperation, AttributeError):
        raise InvoiceError('Choose a GST rate from the list.')
    rate = rate.quantize(Decimal('0.01'))
    if rate not in GST_RATES:
        raise InvoiceError('Choose a GST rate from the list.')
    return rate


def _date(value, field):
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        raise InvoiceError(f'Enter the {field} as a date, like 2026-09-30.')


def _text(value, limit, field=None, required=False):
    text = re.sub(r'\s+', ' ', str(value or '')).strip()[:limit]
    if required and not text:
        raise InvoiceError(f'Add {field}.')
    return text or None


def _f(value):
    return float(value) if value is not None else 0.0


# --------------------------------------------------------------------------
# Customers
# --------------------------------------------------------------------------

def validate_customer(payload, country=None):
    payload = payload or {}
    name = _text(payload.get('name'), 255, 'the customer\'s name', required=True)
    email = _text(payload.get('email'), 255)
    if email and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
        raise InvoiceError('That email address does not look right.')
    cust_country = (str(payload.get('country') or country or '').strip().upper() or None)
    if cust_country and not re.fullmatch(r'[A-Z]{2}', cust_country):
        raise InvoiceError('Choose the customer\'s country.')
    tax_id = re.sub(r'[^A-Z0-9-]', '', str(payload.get('tax_id') or '').upper()) or None
    state = str(payload.get('state_code') or '').strip() or None
    if cust_country == 'IN':
        if tax_id and not GSTIN.match(tax_id):
            raise InvoiceError('That does not look like a GSTIN. It has 15 characters, like 27ABCDE1234F1Z5.')
        if tax_id and not state:
            state = tax_id[:2]
        if state and state not in IN_STATES:
            raise InvoiceError('Choose the customer\'s state.')
        if tax_id and state and tax_id[:2] != state:
            raise InvoiceError('The GSTIN says a different state. The first two digits are the state code.')
    return {
        'name': name,
        'email': email,
        'phone': _text(payload.get('phone'), 32),
        'tax_id': tax_id[:32] if tax_id else None,
        'country': cust_country,
        'state_code': state if cust_country == 'IN' else None,
        'address': _text(payload.get('address'), 1000),
        'notes': _text(payload.get('notes'), 1000),
    }


def save_customer(user, payload, customer=None, now=None):
    from models import db, BusinessProfile, Customer

    now = now or datetime.utcnow()
    profile = BusinessProfile.query.filter_by(user_id=user.id).first()
    values = validate_customer(payload, getattr(profile, 'country', None))
    if customer is None:
        customer = Customer(user_id=user.id, created_at=now)
        db.session.add(customer)
    for field, value in values.items():
        setattr(customer, field, value)
    customer.updated_at = now
    db.session.commit()
    return customer


def delete_customer(customer):
    from models import db

    if customer.invoices.count():
        raise InvoiceError('This customer has invoices, so they stay on the record.')
    db.session.delete(customer)
    db.session.commit()


# --------------------------------------------------------------------------
# Working an invoice out
# --------------------------------------------------------------------------

def seller_view(profile, user):
    """The business as it appears at the top of its invoices."""
    return {
        'name': getattr(profile, 'business_name', None) or user.full_name or user.email,
        'address': getattr(profile, 'address', None),
        'tax_id': getattr(profile, 'tax_registration', None),
        'country': getattr(profile, 'country', None),
        'state_code': getattr(profile, 'state_code', None),
        'state': IN_STATES.get(getattr(profile, 'state_code', None) or ''),
        'email': user.email,
        'upi_id': getattr(profile, 'upi_id', None),
    }


def supply_type_for(profile, customer, place_of_supply=None):
    """Whether GST applies to a sale, and which kind.

    None of it applies unless the business is GST-registered and supplying
    within India. Then the place of supply decides: the seller's own state
    means CGST + SGST; any other means IGST.
    """
    registered = bool(getattr(profile, 'tax_registration', None)) and getattr(profile, 'country', None) == 'IN'
    if not registered:
        return SUPPLY_NONE, None
    customer_country = getattr(customer, 'country', None) or 'IN'
    if customer_country != 'IN':
        return SUPPLY_NONE, None     # an export: zero-rated, no GST charged here
    place = place_of_supply or getattr(customer, 'state_code', None) or getattr(profile, 'state_code', None)
    seller_state = getattr(profile, 'state_code', None) or (profile.tax_registration or '')[:2]
    if not place or place not in IN_STATES:
        raise InvoiceError('Say which state this is supplied to, so Zeno knows whether it is CGST/SGST or IGST.')
    return (SUPPLY_INTRA if place == seller_state else SUPPLY_INTER), place


def compute_lines(raw_lines, supply_type):
    """Each line with its tax split, and the totals. Pure."""
    if not isinstance(raw_lines, list) or not raw_lines:
        raise InvoiceError('Add at least one line to the invoice.')
    if len(raw_lines) > MAX_LINES:
        raise InvoiceError(f'An invoice can have up to {MAX_LINES} lines.')

    lines = []
    subtotal = tax_total = Decimal('0')
    for position, raw in enumerate(raw_lines):
        raw = raw or {}
        description = _text(raw.get('description'), MAX_DESCRIPTION, 'a description to each line', required=True)
        quantity = _quantity(raw.get('quantity'))
        unit_price = _money(raw.get('unit_price'), 'price')
        rate = _rate(raw.get('tax_rate')) if supply_type != SUPPLY_NONE else Decimal('0')
        hsn_sac = re.sub(r'[^0-9]', '', str(raw.get('hsn_sac') or ''))[:8] or None
        if supply_type != SUPPLY_NONE and rate > 0 and not hsn_sac:
            raise InvoiceError(f'Line {position + 1} needs an HSN or SAC code. A GST invoice has to carry one.')

        taxable = (quantity * unit_price).quantize(CENT, rounding=ROUND_HALF_UP)
        tax = (taxable * rate / 100).quantize(CENT, rounding=ROUND_HALF_UP)
        cgst = sgst = igst = Decimal('0')
        if supply_type == SUPPLY_INTRA:
            cgst = (tax / 2).quantize(CENT, rounding=ROUND_HALF_UP)
            sgst = tax - cgst
        elif supply_type == SUPPLY_INTER:
            igst = tax
        lines.append({
            'position': position, 'description': description, 'hsn_sac': hsn_sac,
            'quantity': quantity, 'unit_price': unit_price, 'tax_rate': rate,
            'taxable_value': taxable, 'cgst': cgst, 'sgst': sgst, 'igst': igst,
            'tax_amount': tax, 'total': taxable + tax,
        })
        subtotal += taxable
        tax_total += tax
    return lines, {'subtotal': subtotal, 'tax_total': tax_total, 'total': subtotal + tax_total}


def validate_invoice(payload, profile, customer, today=None):
    """Everything an invoice needs, checked. Returns values ready to store."""
    from utils.tax import get_jurisdiction

    payload = payload or {}
    today = today or date.today()
    issue_date = _date(payload.get('issue_date') or today, 'issue date')
    due_date = _date(payload.get('due_date') or (issue_date + timedelta(days=DEFAULT_TERMS_DAYS)), 'due date')
    if due_date < issue_date:
        raise InvoiceError('The due date cannot be before the invoice date.')
    if issue_date > today + timedelta(days=1):
        raise InvoiceError('An invoice cannot be dated in the future.')

    currency = str(payload.get('currency') or getattr(profile, 'primary_currency', None)
                   or get_jurisdiction(getattr(profile, 'country', None) or 'US')['currency']).upper()
    if not re.fullmatch(r'[A-Z]{3}', currency):
        raise InvoiceError('Choose a currency.')

    supply_type, place = supply_type_for(profile, customer, payload.get('place_of_supply') or None)
    lines, totals = compute_lines(payload.get('lines'), supply_type)
    if totals['total'] <= 0:
        raise InvoiceError('The invoice total has to be more than zero.')

    return {
        'issue_date': issue_date, 'due_date': due_date, 'currency': currency,
        'place_of_supply': place, 'supply_type': supply_type,
        'notes': _text(payload.get('notes'), 2000),
        'lines': lines, **totals,
    }


def _own_customer(user, customer_id):
    import uuid

    from models import db, Customer

    try:
        customer = db.session.get(Customer, uuid.UUID(str(customer_id)))
    except (ValueError, TypeError):
        customer = None
    if customer is None or customer.user_id != user.id:
        raise InvoiceError('Choose who this invoice is for.')
    return customer


def _write_lines(invoice, lines):
    from models import InvoiceLine

    invoice.lines = [InvoiceLine(**line) for line in lines]


def create_invoice(user, payload, today=None):
    from models import db, BusinessProfile, Invoice

    payload = payload or {}
    profile = BusinessProfile.query.filter_by(user_id=user.id).first()
    customer = _own_customer(user, payload.get('customer_id'))
    values = validate_invoice(payload, profile, customer, today)
    lines = values.pop('lines')
    now = datetime.utcnow()
    invoice = Invoice(user_id=user.id, customer_id=customer.id, status=Invoice.STATUS_DRAFT,
                      created_at=now, updated_at=now, **values)
    _write_lines(invoice, lines)
    db.session.add(invoice)
    db.session.commit()
    return invoice


def update_invoice(invoice, payload, today=None):
    """Change a draft. An issued invoice accepts only its notes and due date."""
    from models import db, BusinessProfile, Invoice, User

    payload = payload or {}
    if invoice.status in (Invoice.STATUS_VOID,):
        raise InvoiceError('A void invoice cannot be changed.')
    if invoice.status != Invoice.STATUS_DRAFT:
        if 'due_date' in payload:
            due = _date(payload['due_date'], 'due date')
            if due < invoice.issue_date:
                raise InvoiceError('The due date cannot be before the invoice date.')
            invoice.due_date = due
        if 'notes' in payload:
            invoice.notes = _text(payload.get('notes'), 2000)
        invoice.updated_at = datetime.utcnow()
        db.session.commit()
        return invoice

    user = db.session.get(User, invoice.user_id)
    profile = BusinessProfile.query.filter_by(user_id=user.id).first()
    customer = _own_customer(user, payload.get('customer_id') or invoice.customer_id)
    values = validate_invoice(payload, profile, customer, today)
    lines = values.pop('lines')
    for field, value in values.items():
        setattr(invoice, field, value)
    invoice.customer_id = customer.id
    _write_lines(invoice, lines)
    invoice.updated_at = datetime.utcnow()
    db.session.commit()
    return invoice


def delete_draft(invoice):
    from models import db, Invoice

    if invoice.status != Invoice.STATUS_DRAFT:
        raise InvoiceError('Only a draft can be deleted. Void an issued invoice instead.')
    db.session.delete(invoice)
    db.session.commit()


# --------------------------------------------------------------------------
# Issuing, voiding, paying
# --------------------------------------------------------------------------

def format_number(jurisdiction, series_year, sequence):
    if jurisdiction == 'IN':
        return f'INV/{series_year}-{str(series_year + 1)[-2:]}/{sequence:04d}'
    return f'INV-{series_year}-{sequence:04d}'


def hash_token(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def issue_invoice(invoice, today=None):
    """Give a draft its number and freeze it. Returns the public token, once.

    The number is the next in the business's series for the tax year of the
    issue date. A row lock on the user serialises concurrent issues, so the
    series never skips or repeats.
    """
    from sqlalchemy import func, select

    from models import db, Invoice, User
    from utils.ledger import ACTOR_CUSTOMER, actor

    if invoice.status != Invoice.STATUS_DRAFT:
        raise InvoiceError('This invoice has already been issued.')
    if not invoice.lines:
        raise InvoiceError('Add at least one line to the invoice.')
    today = today or date.today()

    jurisdiction = jurisdiction_for(invoice.user_id)
    series_year = tax_year_for(jurisdiction, invoice.issue_date)

    db.session.execute(select(User.id).where(User.id == invoice.user_id).with_for_update())
    last = db.session.execute(
        select(func.max(Invoice.sequence)).where(
            Invoice.user_id == invoice.user_id, Invoice.series_year == series_year,
        )
    ).scalar() or 0

    token = secrets.token_urlsafe(32)
    with actor(ACTOR_CUSTOMER, actor_id=invoice.user_id, reason='Issued the invoice'):
        invoice.series_year = series_year
        invoice.sequence = last + 1
        invoice.number = format_number(jurisdiction, series_year, last + 1)
        invoice.status = Invoice.STATUS_ISSUED
        invoice.token_hash = hash_token(token)
        invoice.issued_at = datetime.utcnow()
        invoice.updated_at = invoice.issued_at
        db.session.commit()

    # A deposit for it may already be in the books.
    match_deposits(invoice.user_id, today=today)
    return token


def void_invoice(invoice, reason):
    from models import db, Invoice
    from utils.ledger import ACTOR_CUSTOMER, actor

    if invoice.status == Invoice.STATUS_DRAFT:
        raise InvoiceError('A draft is simply deleted; voiding is for issued invoices.')
    if invoice.status == Invoice.STATUS_VOID:
        raise InvoiceError('This invoice is already void.')
    if invoice.payments:
        raise InvoiceError('Money has been recorded against this invoice. Remove the payments first, '
                           'or issue a credit note through your accountant.')
    reason = _text(reason, 255, 'a reason', required=True)
    with actor(ACTOR_CUSTOMER, actor_id=invoice.user_id, reason=reason):
        invoice.status = Invoice.STATUS_VOID
        invoice.void_reason = reason
        invoice.voided_at = datetime.utcnow()
        invoice.updated_at = invoice.voided_at
        db.session.commit()
    return invoice


def _settle(invoice, now=None):
    """Recompute what has come in and whether that closes the invoice."""
    from models import Invoice

    now = now or datetime.utcnow()
    invoice.amount_paid = sum((p.amount for p in invoice.payments), Decimal('0'))
    invoice.tds_withheld = sum((p.tds_withheld for p in invoice.payments), Decimal('0'))
    if invoice.status in (Invoice.STATUS_ISSUED, Invoice.STATUS_PAID):
        settled = invoice.amount_paid + invoice.tds_withheld >= invoice.total
        invoice.status = Invoice.STATUS_PAID if settled else Invoice.STATUS_ISSUED
        invoice.paid_at = (invoice.paid_at or now) if settled else None
    invoice.updated_at = now


def record_payment(invoice, amount, paid_on, source, tds_withheld=0, bank_transaction=None,
                   note=None, confidence=None, actor_kind=None, actor_id=None):
    """Money against an invoice. Refuses more than is outstanding.

    When the payment is a bank deposit, the deposit is marked as income from
    a known client and tied to this payment, so nothing can count it twice
    and no later sync can reclassify it.
    """
    from models import db, Invoice, InvoicePayment
    from utils.income import INCOME, SOURCE_INVOICE
    from utils.ledger import ACTOR_CUSTOMER, actor

    if invoice.status not in (Invoice.STATUS_ISSUED, Invoice.STATUS_PAID):
        raise InvoiceError('Payments go against an issued invoice.')
    amount = _money(amount)
    withheld = _money(tds_withheld or 0, 'TDS')
    if amount <= 0 and withheld <= 0:
        raise InvoiceError('Enter the amount received.')
    paid_on = _date(paid_on, 'payment date')
    outstanding = Decimal(str(invoice.outstanding)).quantize(CENT)
    if amount + withheld > outstanding + CENT:
        raise InvoiceError(f'Only {outstanding:,.2f} is outstanding on this invoice. '
                           'Record the extra against another invoice, or as a credit.')
    if bank_transaction is not None:
        if bank_transaction.user_id != invoice.user_id:
            raise InvoiceError('That deposit is not in these books.')
        if InvoicePayment.query.filter_by(bank_transaction_id=bank_transaction.id).first():
            raise InvoiceError('That deposit is already recorded against an invoice.')

    with actor(actor_kind or ACTOR_CUSTOMER, actor_id=actor_id or invoice.user_id,
               detail={'invoice': invoice.number, 'confidence': confidence},
               reason=note or 'Payment recorded against the invoice'):
        payment = InvoicePayment(
            invoice_id=invoice.id, user_id=invoice.user_id, amount=amount, tds_withheld=withheld,
            paid_on=paid_on, source=source, confidence=confidence, note=_text(note, 255),
            bank_transaction_id=bank_transaction.id if bank_transaction is not None else None,
        )
        db.session.add(payment)
        invoice.payments.append(payment)
        _settle(invoice)
        if bank_transaction is not None:
            bank_transaction.flow_type = INCOME
            bank_transaction.flow_source = SOURCE_INVOICE
            bank_transaction.flow_confidence = Decimal(str(confidence if confidence is not None else 1.0))
            bank_transaction.flow_reason = f'Payment for invoice {invoice.number} from {invoice.customer.name}.'
            bank_transaction.invoice_match_status = 'matched'
        db.session.flush()
        if withheld > 0:
            from utils.tds import expect_credit

            expect_credit(payment, invoice)
        db.session.commit()
    return payment


def remove_payment(payment):
    """Undo a recorded payment. A matched deposit goes back to being unclassified."""
    from models import db
    from utils.ledger import ACTOR_CUSTOMER, actor

    invoice = payment.invoice
    with actor(ACTOR_CUSTOMER, actor_id=invoice.user_id, reason='Payment removed from the invoice'):
        txn = payment.bank_transaction
        if txn is not None:
            txn.flow_source = None
            txn.flow_confidence = None
            txn.flow_reason = None
            txn.invoice_match_status = None
        from utils.tds import withdraw_expected

        withdraw_expected(payment)
        invoice.payments.remove(payment)
        db.session.delete(payment)
        _settle(invoice)
        db.session.commit()
    return invoice


# --------------------------------------------------------------------------
# Matching deposits to invoices
# --------------------------------------------------------------------------

def _name_tokens(name):
    return {w for w in re.findall(r'[A-Z0-9]{3,}', (name or '').upper()) if w not in GENERIC_WORDS}


def _tolerance(amount):
    # A rupee or a dollar, or a tenth of a percent on a big invoice: bank
    # rounding, not a different amount.
    return max(Decimal('1.00'), (amount * Decimal('0.001')).quantize(CENT))


def deposit_candidates(transaction, invoices):
    """Which open invoices a deposit could be paying, best first.

    Each candidate says how sure Zeno is and why, and whether the amount is
    the invoice net of a standard TDS rate (with the tax that implies).
    """
    from decimal import Decimal as D

    amount = D(str(transaction.amount or 0))
    if amount >= 0:
        return []
    inflow = -amount
    when = transaction.date
    narration = f'{transaction.name or ""} {transaction.merchant_name or ""}'.upper()
    haystack_tokens = set(re.findall(r'[A-Z0-9]{3,}', narration))

    found = []
    for invoice in invoices:
        if (invoice.currency or 'USD').upper() != (transaction.iso_currency or 'USD').upper():
            continue
        if when and (when < invoice.issue_date - timedelta(days=7) or when > invoice.issue_date + MATCH_WINDOW):
            continue
        outstanding = D(str(invoice.outstanding)).quantize(CENT)
        if outstanding <= 0:
            continue

        name_hit = bool(_name_tokens(invoice.customer.name) & haystack_tokens)
        number_hit = bool(invoice.number) and re.sub(r'[^A-Z0-9]', '', invoice.number.upper()) in re.sub(r'[^A-Z0-9]', '', narration)
        tol = _tolerance(outstanding)

        confidence, tds, section, why = None, D('0'), None, None
        if abs(inflow - outstanding) <= tol:
            confidence, why = 0.92, 'the full amount outstanding'
        else:
            for rate, sec in TDS_RATES:
                net = (outstanding * (1 - rate)).quantize(CENT)
                if abs(inflow - net) <= tol:
                    confidence, tds, section = 0.9, outstanding - inflow, sec
                    why = f'the amount outstanding less {int(rate * 100)}% TDS'
                    break
        if confidence is None:
            if inflow < outstanding and (name_hit or number_hit):
                confidence, why = 0.6, 'part of the amount outstanding'
            elif name_hit or number_hit:
                confidence, why = 0.45, 'the same client, but a different amount'
            else:
                continue
        if number_hit:
            confidence = max(confidence, 0.97)
        elif name_hit:
            confidence = min(confidence + 0.08, 0.98)

        found.append({
            'invoice': invoice,
            'invoice_id': str(invoice.id),
            'number': invoice.number,
            'customer': invoice.customer.name,
            'outstanding': float(outstanding),
            'confidence': round(confidence, 2),
            'tds_withheld': float(tds),
            'tds_section': section,
            'partial': inflow < outstanding - tol and tds == 0,
            'named': bool(name_hit or number_hit),
            'reason': f'{"Names the invoice" if number_hit else "Names the client" if name_hit else "Amount is"}'
                      f' — {why}.' if (number_hit or name_hit) else f'Amount is {why}.',
        })
    found.sort(key=lambda c: (-c['confidence'], c['invoice'].issue_date))
    return found


def open_invoices(user_id):
    from models import Invoice

    return Invoice.query.filter(
        Invoice.user_id == user_id, Invoice.status == Invoice.STATUS_ISSUED,
    ).order_by(Invoice.issue_date.asc()).all()


def _matchable_deposits(user_id, transactions=None):
    from models import BankTransaction, InvoicePayment
    from utils.income import INCOME, SOURCE_USER

    if transactions is None:
        transactions = BankTransaction.query.filter(
            BankTransaction.user_id == user_id, BankTransaction.amount < 0,
            BankTransaction.pending.is_(False),
        ).all()
    taken = {
        p.bank_transaction_id for p in InvoicePayment.query.filter_by(user_id=user_id).all()
        if p.bank_transaction_id
    }
    for txn in transactions:
        if float(txn.amount or 0) >= 0 or txn.id in taken:
            continue
        if txn.invoice_match_status is not None:
            continue
        # The customer said this is not income: their word stands.
        if txn.flow_source == SOURCE_USER and txn.flow_type != INCOME:
            continue
        yield txn


def match_deposits(user_id, today=None, transactions=None):
    """Tie deposits to the invoices they clearly pay. Returns how many.

    Only the unambiguous case is taken: one invoice fits and nothing else
    comes close. Everything less certain waits for the customer, who sees it
    as a question in the month's close.
    """
    from utils.close import closed_ranges, in_closed_range
    from utils.ledger import ACTOR_RULE

    invoices = open_invoices(user_id)
    if not invoices:
        return 0
    locked = closed_ranges(user_id)
    matched = 0
    for txn in list(_matchable_deposits(user_id, transactions)):
        if in_closed_range(locked, txn.date):
            continue
        candidates = deposit_candidates(txn, invoices)
        if not candidates:
            continue
        best = candidates[0]
        runner_up = candidates[1] if len(candidates) > 1 else None
        # Unambiguous: nothing else comes close, or the narration names this
        # client (or invoice) and names no other.
        clear = runner_up is None or (
            best['confidence'] - runner_up['confidence'] >= AMBIGUITY_GAP
            or (best['named'] and not runner_up['named'])
        )
        if best['confidence'] < AUTO_MATCH_AT or not clear or best['partial']:
            continue
        record_payment(
            best['invoice'], -float(txn.amount), txn.date, 'rule',
            tds_withheld=best['tds_withheld'], bank_transaction=txn,
            note=best['reason'], confidence=best['confidence'],
            actor_kind=ACTOR_RULE, actor_id='invoice-matcher',
        )
        matched += 1
        invoices = [i for i in invoices if i.outstanding > 0]
    return matched


def candidates_for_transaction(transaction):
    return deposit_candidates(transaction, open_invoices(transaction.user_id))


def match_transaction(transaction, invoice, customer_id, tds_withheld=None):
    """The customer says which invoice a deposit pays."""
    from utils.ledger import ACTOR_CUSTOMER

    candidates = {c['invoice_id']: c for c in candidates_for_transaction(transaction)}
    guess = candidates.get(str(invoice.id))
    withheld = tds_withheld if tds_withheld is not None else (guess['tds_withheld'] if guess else 0)
    return record_payment(
        invoice, -float(transaction.amount), transaction.date, 'customer',
        tds_withheld=withheld, bank_transaction=transaction, confidence=1.0,
        note='You said this deposit pays the invoice',
        actor_kind=ACTOR_CUSTOMER, actor_id=customer_id,
    )


def dismiss_match(transaction):
    """The customer says a deposit is not an invoice payment. Zeno stops asking."""
    from models import db

    transaction.invoice_match_status = 'none'
    db.session.commit()
    return transaction


# --------------------------------------------------------------------------
# What is owed
# --------------------------------------------------------------------------

def receivables(user_id, today=None):
    """Who owes what, and how much of it is late."""
    today = today or date.today()
    rows = open_invoices(user_id)
    outstanding = overdue = Decimal('0')
    overdue_count = 0
    by_customer = {}
    for inv in rows:
        due = Decimal(str(inv.outstanding))
        outstanding += due
        if inv.due_date < today:
            overdue += due
            overdue_count += 1
        bucket = by_customer.setdefault(inv.customer.name, {'customer': inv.customer.name, 'outstanding': Decimal('0'), 'invoices': 0})
        bucket['outstanding'] += due
        bucket['invoices'] += 1
    customers = sorted(by_customer.values(), key=lambda b: (-b['outstanding'], b['customer']))
    return {
        'outstanding': float(outstanding),
        'overdue': float(overdue),
        'overdue_count': overdue_count,
        'open_count': len(rows),
        'by_customer': [{**b, 'outstanding': float(b['outstanding'])} for b in customers[:20]],
    }


def overdue_invoices(user_id, on_or_before):
    from models import Invoice

    return [
        i for i in Invoice.query.filter(
            Invoice.user_id == user_id, Invoice.status == Invoice.STATUS_ISSUED,
            Invoice.due_date < on_or_before,
        ).all() if i.outstanding > 0
    ]


# --------------------------------------------------------------------------
# GST on sales
# --------------------------------------------------------------------------

def gst_output(user_id, start, end):
    """Tax charged on sales issued in a date range: what a GST return reports."""
    from models import Invoice

    rows = Invoice.query.filter(
        Invoice.user_id == user_id,
        Invoice.status.in_((Invoice.STATUS_ISSUED, Invoice.STATUS_PAID)),
        Invoice.issue_date >= start, Invoice.issue_date <= end,
    ).all()
    taxable = cgst = sgst = igst = Decimal('0')
    exports = Decimal('0')
    for inv in rows:
        for line in inv.lines:
            taxable += line.taxable_value
            cgst += line.cgst
            sgst += line.sgst
            igst += line.igst
        if inv.supply_type == SUPPLY_NONE:
            exports += inv.subtotal
    return {
        'invoices': len(rows),
        'taxable_value': float(taxable),
        'cgst': float(cgst), 'sgst': float(sgst), 'igst': float(igst),
        'output_tax': float(cgst + sgst + igst),
        'without_gst': float(exports),
    }


# --------------------------------------------------------------------------
# Views
# --------------------------------------------------------------------------

def amount_in_words(amount, currency='INR'):
    """"Rupees one lakh twenty thousand only" -- what an Indian invoice carries."""
    amount = Decimal(str(amount)).quantize(CENT)
    whole = int(amount)
    paise = int((amount - whole) * 100)
    ones = ['', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten',
            'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen']
    tens = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety']

    def below_thousand(n):
        words = []
        if n >= 100:
            words.append(f'{ones[n // 100]} hundred')
            n %= 100
        if n >= 20:
            words.append(tens[n // 10] + (f'-{ones[n % 10]}' if n % 10 else ''))
        elif n:
            words.append(ones[n])
        return ' '.join(words)

    def indian(n):
        parts = []
        for value, label in ((10_000_000, 'crore'), (100_000, 'lakh'), (1000, 'thousand')):
            if n >= value:
                parts.append(f'{below_thousand(n // value)} {label}')
                n %= value
        if n:
            parts.append(below_thousand(n))
        return ' '.join(parts) or 'zero'

    def western(n):
        parts = []
        for value, label in ((1_000_000_000, 'billion'), (1_000_000, 'million'), (1000, 'thousand')):
            if n >= value:
                parts.append(f'{below_thousand(n // value)} {label}')
                n %= value
        if n:
            parts.append(below_thousand(n))
        return ' '.join(parts) or 'zero'

    if currency == 'INR':
        text = f'Rupees {indian(whole)}'
        if paise:
            text += f' and {indian(paise)} paise'
    else:
        unit, cent = {'USD': ('dollars', 'cents'), 'EUR': ('euros', 'cents'), 'GBP': ('pounds', 'pence')}.get(currency, (currency, 'cents'))
        text = f'{unit.capitalize()} {western(whole)}'
        if paise:
            text += f' and {western(paise)} {cent}'
    return text[0].upper() + text[1:] + ' only'


def upi_link(profile, invoice):
    """A UPI intent the customer's client can pay with. Only when there is a UPI id."""
    from urllib.parse import quote

    vpa = getattr(profile, 'upi_id', None)
    if not vpa or (invoice.currency or '').upper() != 'INR' or invoice.outstanding <= 0:
        return None
    payee = getattr(profile, 'business_name', None) or 'Payee'
    return (f'upi://pay?pa={quote(vpa)}&pn={quote(payee[:50])}&am={invoice.outstanding:.2f}'
            f'&cu=INR&tn={quote((invoice.number or "Invoice")[:40])}')


def share_link(token):
    from flask import current_app

    frontend = current_app.config.get('FRONTEND_URL', 'https://zeno.example.com').rstrip('/')
    return f'{frontend}/invoice#{token}'


def find_invoice(token):
    from models import Invoice

    if not token or len(token) > 128:
        return None
    return Invoice.query.filter_by(token_hash=hash_token(token)).first()


def invoice_view(invoice, profile, user, today=None):
    today = today or date.today()
    jurisdiction = getattr(profile, 'country', None) or 'US'
    return {
        'id': str(invoice.id),
        'number': invoice.number,
        'status': invoice.status,
        'overdue': invoice.status == 'issued' and invoice.due_date < today and invoice.outstanding > 0,
        'issue_date': invoice.issue_date.isoformat(),
        'due_date': invoice.due_date.isoformat(),
        'currency': invoice.currency,
        'series_label': tax_year_label(jurisdiction, invoice.series_year) if invoice.series_year else None,
        'place_of_supply': invoice.place_of_supply,
        'place_of_supply_name': IN_STATES.get(invoice.place_of_supply or ''),
        'supply_type': invoice.supply_type,
        'subtotal': _f(invoice.subtotal),
        'tax_total': _f(invoice.tax_total),
        'cgst': float(sum((l.cgst for l in invoice.lines), Decimal('0'))),
        'sgst': float(sum((l.sgst for l in invoice.lines), Decimal('0'))),
        'igst': float(sum((l.igst for l in invoice.lines), Decimal('0'))),
        'total': _f(invoice.total),
        'amount_paid': _f(invoice.amount_paid),
        'tds_withheld': _f(invoice.tds_withheld),
        'outstanding': invoice.outstanding,
        'amount_in_words': amount_in_words(invoice.total, invoice.currency),
        'notes': invoice.notes,
        'customer': invoice.customer.to_dict(),
        'seller': seller_view(profile, user),
        'lines': [l.to_dict() for l in invoice.lines],
        'payments': [p.to_dict() for p in invoice.payments],
        'upi_link': upi_link(profile, invoice),
        'issued_at': invoice.issued_at.isoformat() + 'Z' if invoice.issued_at else None,
        'paid_at': invoice.paid_at.isoformat() + 'Z' if invoice.paid_at else None,
        'voided_at': invoice.voided_at.isoformat() + 'Z' if invoice.voided_at else None,
        'void_reason': invoice.void_reason,
        'has_link': bool(invoice.token_hash),
    }


def public_view(invoice, profile, user):
    """What the client sees: the invoice, and nothing about the books behind it."""
    from models import Invoice

    if invoice.status == Invoice.STATUS_VOID:
        raise InvoiceGone('This invoice has been cancelled by the sender.')
    view = invoice_view(invoice, profile, user)
    return {k: v for k, v in view.items() if k not in ('payments', 'has_link', 'id')} | {
        'customer': {k: v for k, v in view['customer'].items() if k in ('name', 'tax_id', 'address', 'state_code')},
        # The seller's contact stays: the client needs a way to reply.
        'seller': dict(view['seller']),
    }


def list_view(invoice, today=None):
    today = today or date.today()
    return {
        'id': str(invoice.id),
        'number': invoice.number,
        'status': invoice.status,
        'overdue': invoice.status == 'issued' and invoice.due_date < today and invoice.outstanding > 0,
        'customer': invoice.customer.name,
        'customer_id': str(invoice.customer_id),
        'issue_date': invoice.issue_date.isoformat(),
        'due_date': invoice.due_date.isoformat(),
        'currency': invoice.currency,
        'total': _f(invoice.total),
        'outstanding': invoice.outstanding,
        'amount_paid': _f(invoice.amount_paid),
        'tds_withheld': _f(invoice.tds_withheld),
    }
