"""UPI for Indian merchants: what the rail costs, and what it discloses.

UPI is how an Indian business gets paid, and from 15 October 2026 it stops
being free: a merchant discount rate applies to person-to-merchant payments
above a threshold, and the merchant pays it. Two things follow that a
bookkeeping product is the right place to hold.

**The exemption is a cliff, not a slope.** A merchant receiving under ₹1
lakh a month over UPI pays nothing at all; one rupee over and every
qualifying payment that month carries a fee. Nobody can feel that boundary
from their bank app. Zeno can see it coming mid-month and say so.

**The fee is charged by someone else.** It is deducted by the bank or the
payment aggregator, not computed by the merchant, so it is exactly the kind
of charge that goes unchecked for years. Zeno works out what the rule says
the month should cost and holds it against what was actually taken.

There is a third thing, and it is the uncomfortable one. A fee that starts
above ₹2,000 is an invitation to ask a customer for two payments of ₹1,200
instead of one of ₹2,400. Zeno does not do that and does not suggest it: it
is fee avoidance on a rail the tax department reads, the split is visible in
the same data, and a business whose books show it has made itself
interesting to look at. Where the pattern is already in the data Zeno says
so plainly, as something to know about rather than an accusation.

Every rate and threshold here is dated and carries `confirmed`, the same way
`utils/tax.IN_SLABS` does. Nothing in this file is a filing position until a
Chartered Accountant has checked it.
"""

import re
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

PAISE = Decimal('0.01')

#: Merchant discount rate on UPI, by the date it takes effect. Newest last.
#:
#: `confirmed` is False until someone has read the NPCI/RBI circular itself.
#: Until then every figure Zeno shows from it says so, and no total that
#: depends on it is presented as owed.
MDR_RULES = [
    {
        'effective_from': date(2026, 10, 15),
        'confirmed': False,
        'source': 'MDR on person-to-merchant UPI, reported as effective 15 October 2026',
        # 0.4% of the payment, on payments *above* ₹2,000. A payment of
        # exactly ₹2,000 is free.
        'rate': Decimal('0.004'),
        'applies_above': Decimal('2000'),
        # The fee stops growing at ₹300, which 0.4% reaches at ₹75,000.
        'fee_cap': Decimal('300'),
        # A merchant receiving less than this over UPI in a calendar month
        # pays nothing that month, whatever the individual payments were.
        'monthly_exemption': Decimal('100000'),
        # Person-to-person transfers are outside it at any amount.
        'p2p_free': True,
    },
]

#: How close to the exemption a merchant should be told they are getting.
WARN_AT = Decimal('0.85')

#: A payment split to duck the threshold looks like this: the same payer,
#: within a short window, each part under the threshold, together over it.
SPLIT_WINDOW = timedelta(days=2)
SPLIT_MIN_PART = Decimal('500')

#: Narrations that say the money moved over UPI. Banks write these
#: differently but all of them name the rail or carry a VPA.
_UPI_MARKS = re.compile(r'\bUPI\b|\bBHIM\b|\bVPA\b|@(?:ok[a-z]+|ybl|ibl|axl|paytm|apl|upi|sbi|hdfcbank|icici|axisbank)\b', re.I)

#: What a bank calls the charge when it takes it.
_CHARGE_MARKS = re.compile(r'\b(MDR|MERCHANT\s*DISCOUNT|UPI\s*(CHARGE|CHG|FEE|COMM)|PG\s*CHARGE|'
                           r'PAYMENT\s*GATEWAY\s*(CHARGE|FEE)|COLLECT\s*FEE)\b', re.I)


class UpiError(Exception):
    """Something the customer can act on. The message is written for them."""


def _money(value):
    return Decimal(str(value or 0)).quantize(PAISE, rounding=ROUND_HALF_UP)


def _f(value):
    return float(_money(value))


# --------------------------------------------------------------------------
# The rule
# --------------------------------------------------------------------------

def rule_on(day):
    """The MDR rule in force on a date, or None if UPI was still free."""
    in_force = [r for r in MDR_RULES if r['effective_from'] <= day]
    return in_force[-1] if in_force else None


def rule_ahead(day):
    """The rule to cost a month against: the one in force, or the next one.

    Before a rule starts, the useful question is not "what did this cost"
    -- nothing -- but "what would this have cost". That is the whole reason
    to tell someone in September about October.
    """
    current = rule_on(day)
    if current is not None:
        return current
    upcoming = [r for r in MDR_RULES if r['effective_from'] > day]
    return upcoming[0] if upcoming else None


def fee_for(amount, rule):
    """What one payment costs the merchant under a rule.

    Free at or below the threshold, a flat percentage above it, and never
    more than the cap.

    The percentage is of the **whole payment**, not of the part above the
    threshold. The stated cap settles which it is without needing the
    circular: 0.4% of ₹75,000 is exactly ₹300, the cap, and 0.4% of the
    excess over ₹2,000 would only be ₹292. A rule whose cap is reached
    precisely at the stated amount is a rule charged on the whole.
    """
    if rule is None:
        return Decimal('0')
    amount = _money(amount)
    if amount <= rule['applies_above']:
        return Decimal('0')
    fee = (amount * rule['rate']).quantize(PAISE, rounding=ROUND_HALF_UP)
    return min(fee, rule['fee_cap'])


def rule_view(rule):
    """The rule as a customer reads it. None when nothing applies yet."""
    if rule is None:
        return None
    return {
        'effective_from': rule['effective_from'].isoformat(),
        'confirmed': rule['confirmed'],
        'source': rule['source'],
        'rate_percent': float(rule['rate'] * 100),
        'applies_above': _f(rule['applies_above']),
        'fee_cap': _f(rule['fee_cap']),
        # The amount at which the percentage reaches the cap.
        'cap_reached_at': _f((rule['fee_cap'] / rule['rate']).quantize(PAISE)),
        'monthly_exemption': _f(rule['monthly_exemption']),
        'p2p_free': rule['p2p_free'],
    }


# --------------------------------------------------------------------------
# Reading the bank
# --------------------------------------------------------------------------

def looks_like_upi(transaction):
    """Whether this line of the statement moved over UPI."""
    text = f"{getattr(transaction, 'name', '') or ''} {getattr(transaction, 'merchant_name', '') or ''}"
    return bool(_UPI_MARKS.search(text))


def looks_like_upi_charge(transaction):
    """Whether this outgoing line is the rail's own fee rather than a purchase."""
    text = f"{getattr(transaction, 'name', '') or ''} {getattr(transaction, 'merchant_name', '') or ''}"
    return bool(_CHARGE_MARKS.search(text))


def _upi_rows(user_id, start, end):
    from models import BankTransaction

    rows = BankTransaction.query.filter(
        BankTransaction.user_id == user_id,
        BankTransaction.date >= start,
        BankTransaction.date <= end,
        BankTransaction.pending.is_(False),
    ).all()
    return [t for t in rows if looks_like_upi(t)]


def _is_to_the_business(transaction):
    """Whether a UPI credit is a customer paying the business (P2M).

    Zeno does not get told P2M or P2P by the bank, and guessing it from a
    VPA would be a guess. What it does have is the classification the
    customer has already confirmed or corrected: money counted as business
    income is money a customer paid the business. That is the same fact the
    fee turns on, and it is the customer's own answer rather than ours.
    """
    from utils.income import COUNTS_AS_BUSINESS_INCOME

    return (getattr(transaction, 'flow_type', None) or 'income') in COUNTS_AS_BUSINESS_INCOME


def _unsure(transaction):
    from utils.income import SOURCE_INVOICE, SOURCE_USER

    if transaction.flow_source in (SOURCE_USER, SOURCE_INVOICE):
        return False
    confidence = transaction.flow_confidence
    return confidence is None or float(confidence) < 0.7


# --------------------------------------------------------------------------
# What a month costs
# --------------------------------------------------------------------------

def month_cost(user_id, year, month, today=None):
    """What UPI cost the business this month, and what is about to.

    Reports the exemption test on *all* UPI received, not only what is
    classified as a customer payment. That is the cautious reading: it puts
    the merchant over the line sooner, so the warning comes early rather
    than the bill coming as a surprise. Both figures are returned so the
    difference is visible and a CA can settle it.
    """
    from utils.close import month_bounds

    start, end = month_bounds(year, month)
    today = today or date.today()
    rule = rule_on(end)
    # What is actually charged comes from the rule in force; what *would* be
    # comes from the next one, so the months before it starts are not blank.
    reference = rule_ahead(end)

    rows = _upi_rows(user_id, start, end)
    credits = [t for t in rows if float(t.amount or 0) < 0]

    received = Decimal('0')
    to_business = Decimal('0')
    personal = Decimal('0')
    chargeable = []
    unsure_count = 0

    for txn in credits:
        amount = _money(abs(float(txn.amount)))
        received += amount
        if _is_to_the_business(txn):
            to_business += amount
            if _unsure(txn):
                unsure_count += 1
            if reference is not None and amount > reference['applies_above']:
                chargeable.append((txn, amount, fee_for(amount, reference)))
        else:
            personal += amount

    exemption = reference['monthly_exemption'] if reference else None
    # Only a rule actually in force can exempt a month; before it starts,
    # nothing is charged for a different reason.
    exempt = bool(rule) and received < exemption
    # Nothing is charged in a month the rule had not started in, and nothing
    # in a month under the exemption. The forecast is reported separately as
    # would_be_fee so the difference is never read as a bill.
    charged_this_month = rule is not None and not exempt
    fee_total = (sum((f for _t, _a, f in chargeable), Decimal('0'))
                 if charged_this_month else Decimal('0'))

    # A month still running is a forecast, not a bill.
    in_progress = start <= today <= end
    headroom = (exemption - received) if exemption is not None else None

    charges_seen = [
        t for t in rows
        if float(t.amount or 0) > 0 and looks_like_upi_charge(t)
    ]
    charged = sum((_money(float(t.amount)) for t in charges_seen), Decimal('0'))

    return {
        'year': year,
        'month': month,
        'start': start.isoformat(),
        'end': end.isoformat(),
        'in_progress': in_progress,
        'rule': rule_view(rule),
        'rule_ahead': rule_view(reference),
        'received': _f(received),
        'received_from_customers': _f(to_business),
        'received_personal': _f(personal),
        'credits': len(credits),
        # The exemption, and how close the month is to losing it.
        'exempt': exempt,
        'exemption': _f(exemption) if exemption is not None else None,
        'headroom': _f(headroom) if headroom is not None and headroom > 0 else 0.0,
        'near_exemption': bool(
            rule and exempt and received >= exemption * WARN_AT
        ),
        'would_be_fee': _f(sum((f for _t, _a, f in chargeable), Decimal('0'))),
        'chargeable_count': len(chargeable) if charged_this_month else 0,
        'would_be_chargeable_count': len(chargeable),
        'estimated_fee': _f(fee_total),
        # What the rail actually took, so the two can be held together.
        'charged_seen': _f(charged),
        'charges_seen_count': len(charges_seen),
        'unclassified_credits': unsure_count,
        'largest': sorted(
            [{'id': str(t.id), 'name': t.merchant_name or t.name,
              'date': t.date.isoformat() if t.date else None,
              'amount': _f(a), 'fee': _f(f)} for t, a, f in chargeable],
            key=lambda r: -r['amount'],
        )[:10],
    }


def year_cost(user_id, year=None, today=None):
    """Every month of a tax year, and what the rail cost across it."""
    from utils.tax import current_tax_year, tax_year_bounds, tax_year_label

    today = today or date.today()
    year = year if year is not None else current_tax_year('IN', today)
    start, end = tax_year_bounds('IN', year)

    months = []
    cursor = start
    while cursor <= end:
        if cursor <= today:
            months.append(month_cost(user_id, cursor.year, cursor.month, today))
        cursor = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)

    return {
        'year': year,
        'year_label': tax_year_label('IN', year),
        'rule': rule_view(rule_on(min(end, today))),
        'estimated_fee': round(sum(m['estimated_fee'] for m in months), 2),
        'charged_seen': round(sum(m['charged_seen'] for m in months), 2),
        'received': round(sum(m['received'] for m in months), 2),
        'months_charged': sum(1 for m in months if m['estimated_fee'] > 0),
        'months': months,
    }


# --------------------------------------------------------------------------
# Holding the rail to its own rule
# --------------------------------------------------------------------------

#: A month's charges can differ from the estimate by this much before it is
#: worth a customer's attention -- rounding, a payment dated either side of
#: a month end, a refund reversing a fee.
RECONCILE_TOLERANCE = Decimal('10')


def reconcile(user_id, year, month, today=None):
    """What the rule says the month cost, against what was actually taken.

    A fee computed by someone else and deducted automatically is the kind of
    charge nobody checks. This is the check.
    """
    from utils.tax import inr

    month = month_cost(user_id, year, month, today)
    expected = _money(month['estimated_fee'])
    charged = _money(month['charged_seen'])
    difference = charged - expected

    if month['in_progress']:
        verdict, message = 'in_progress', 'This month is still running, so there is nothing to settle yet.'
    elif not month['charges_seen_count'] and expected > 0:
        verdict = 'not_charged_yet'
        message = ('Zeno has not seen a UPI charge for this month yet. It may arrive with the next '
                   'statement, or your provider may bill it separately.')
    elif abs(difference) <= RECONCILE_TOLERANCE:
        verdict, message = 'agrees', 'What you were charged matches the rule.'
    elif difference > 0:
        verdict = 'charged_more'
        message = (f'You were charged {inr(difference)} more than the rule works out to. '
                   'Worth asking your payment provider for the breakdown.')
    else:
        verdict = 'charged_less'
        message = (f'You were charged {inr(abs(difference))} less than the rule works out to. '
                   'Nothing to do, but the difference may arrive later.')

    return {
        **month,
        'expected_fee': _f(expected),
        'difference': _f(difference),
        'verdict': verdict,
        'message': message,
    }


# --------------------------------------------------------------------------
# The pattern nobody should be running
# --------------------------------------------------------------------------

def _payer_of(transaction):
    """Who sent a UPI credit, as a name rather than a whole narration.

    Two payments from the same person carry different references, so the
    raw narration is never the same string twice. The payee parser already
    knows how to pull a name out of an Indian narration; without it every
    payment looks like a different payer and a split is invisible.
    """
    from utils.bank_providers.statement import payee_from_narration

    name = (transaction.merchant_name
            or payee_from_narration(transaction.name or '')
            or '')
    return ' '.join(name.split()).upper()[:60]


def split_suspects(user_id, start, end):
    """Payments from one payer, close together, each just under the threshold.

    Surfaced because it is visible in the same data a department reads, not
    because Zeno is judging it. A business that sees the pattern can explain
    it -- two genuine sales in a day is an ordinary thing -- or stop it.
    """
    rule = rule_ahead(end)
    if rule is None:
        return []

    rows = [t for t in _upi_rows(user_id, start, end)
            if float(t.amount or 0) < 0 and _is_to_the_business(t)]

    by_payer = {}
    for txn in rows:
        amount = _money(abs(float(txn.amount)))
        if amount > rule['applies_above'] or amount < SPLIT_MIN_PART:
            continue                       # only parts that duck the threshold
        key = _payer_of(txn)
        if not key:
            continue
        by_payer.setdefault(key, []).append((txn, amount))

    found = []
    for payer, payments in by_payer.items():
        payments.sort(key=lambda p: p[0].date or date.min)
        for i, (first, first_amount) in enumerate(payments):
            window = [(t, a) for t, a in payments[i + 1:]
                      if t.date and first.date and t.date - first.date <= SPLIT_WINDOW]
            if not window:
                continue
            total = first_amount + sum(a for _t, a in window)
            if total <= rule['applies_above']:
                continue
            found.append({
                'payer': payer.title(),
                'from': first.date.isoformat() if first.date else None,
                'payments': len(window) + 1,
                'total': _f(total),
                'fee_if_one_payment': _f(fee_for(total, rule)),
                'amounts': [_f(first_amount)] + [_f(a) for _t, a in window],
            })
            break                          # one observation per payer is enough
    return sorted(found, key=lambda r: -r['total'])[:20]


# --------------------------------------------------------------------------
# The whole picture
# --------------------------------------------------------------------------

def overview(user_id, today=None):
    """What a merchant needs to know about UPI right now.

    Returns None where it does not apply: outside India, or before any rule
    takes effect and with nothing to report.
    """
    from utils.close import month_bounds
    from utils.tax import jurisdiction_for

    if jurisdiction_for(user_id) != 'IN':
        return None

    today = today or date.today()
    this_month = month_cost(user_id, today.year, today.month, today)
    previous = (month_bounds(today.year, today.month)[0] - timedelta(days=1))
    last_month = month_cost(user_id, previous.year, previous.month, today)
    rule = rule_on(today)

    headline, note = _headline(this_month, last_month, rule, today)
    start, end = month_bounds(today.year, today.month)

    return {
        'applies': rule is not None,
        'starts_on': MDR_RULES[0]['effective_from'].isoformat(),
        'rule': rule_view(rule) or rule_view(MDR_RULES[0]),
        'headline': headline,
        'note': note,
        'this_month': this_month,
        'last_month': last_month,
        'year': year_cost(user_id, today=today),
        'splits': split_suspects(user_id, start, end),
        'disclaimer': (
            'Worked out from the UPI credits in your bank data, under a rule that has not been '
            'confirmed against the circular yet. It is an estimate of what your provider will '
            'charge, not a bill, and not tax advice.'
        ),
    }


def _headline(this_month, last_month, rule, today):
    """One sentence a merchant can act on, and the reason under it.

    Every figure goes through `inr`: rupees group in lakhs and crores, and
    "₹100,000" where a customer expects "₹1,00,000" reads as a foreign
    product doing arithmetic about someone else's money.
    """
    from utils.tax import inr

    if rule is None:
        starts = MDR_RULES[0]['effective_from']
        days = (starts - today).days
        would = this_month['would_be_chargeable_count']
        if would:
            return (
                f'From {starts.strftime("%d %B %Y")}, {would} of this month\'s payments would carry a fee.',
                f'That is {days} days away. On this month so far it would have cost about '
                f'{inr(this_month["would_be_fee"])}, unless you stay under the '
                f'{inr(this_month["exemption"])} exemption.'
                if this_month['exemption'] else '',
            )
        return (f'UPI is free for you until {starts.strftime("%d %B %Y")}.', '')

    if this_month['exempt'] and this_month['near_exemption']:
        return (
            f'{inr(this_month["headroom"])} of UPI left this month before payments start carrying a fee.',
            f'Under {inr(this_month["exemption"])} received in a month, UPI costs you nothing. '
            f'You are at {inr(this_month["received"])}.',
        )
    if this_month['exempt']:
        return (
            'UPI is costing you nothing this month.',
            f'You have received {inr(this_month["received"])} of the {inr(this_month["exemption"])} '
            'a month that stays free.',
        )
    return (
        f'About {inr(this_month["estimated_fee"])} of UPI fees this month.',
        f'{this_month["chargeable_count"]} payment(s) above {inr(this_month["rule"]["applies_above"])}, '
        f'at {this_month["rule"]["rate_percent"]}%'
        + (f', capped at {inr(this_month["rule"]["fee_cap"])} each.' if this_month['rule'] else '.'),
    )
