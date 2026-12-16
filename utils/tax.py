"""Tax jurisdiction layer.

Tax is local. Per the Operating Note ("The global vision"), the ledger, the
evidence, the categorization and the reconciliation are one shared global
core; the tax rules are a per-country layer bolted to the side of it. This
module is that layer. Adding a country means adding an entry to JURISDICTIONS
and, where its rules differ in kind rather than in numbers, a small function
here -- never editing code elsewhere.

Two countries today:

  US  Schedule C. Calendar year. Income minus deductions, set aside at a
      flat, disclosed rate. Quarterly estimated payments.

  IN  ITR-3 / ITR-4. Fiscal year April to March. Most independent businesses
      are taxed under a *presumptive* scheme -- a fixed share of receipts is
      deemed to be profit, and no expense books are needed for tax -- so the
      estimate here follows the scheme the business would actually use:
      section 44ADA for professionals, 44AD for other businesses, and real
      income minus expenses above the limits or for companies. Tax comes
      from the slabs of the new regime, with the rebate and the cess.
      Advance tax in four instalments, or one for presumptive taxpayers.

Language rule, also from the Operating Note ("The conversion moment"): every
number here is a *potential* deduction and an *estimated* set-aside, at a
disclosed rate, needing review. Nothing in this file may produce a value that
a caller could honestly label "your tax bill" or "you will save".

Which jurisdiction a customer is in comes from what their business told us
(BusinessProfile.country). Every function takes an explicit jurisdiction and
resolves it from the customer when not given, so old callers stay correct
without each of them learning about countries.

Backs /api/stats/deductions, /api/stats/tax-estimate, the reminders, the
accountant package and the Ask Zeno chat tools.
"""

import re
from datetime import date, timedelta

#: Indian income tax slabs, new regime, by the fiscal year they apply to
#: (keyed by the year the FY starts in). Each entry is (upper bound of the
#: slab, rate); the last bound is None. Confirmed means checked against the
#: Finance Act; an unconfirmed year reuses the last confirmed slabs and says
#: so in every estimate. A Chartered Accountant must confirm these before a
#: customer relies on them.
IN_SLABS = {
    2025: {
        'confirmed': True,
        'slabs': ((400_000, 0.0), (800_000, 0.05), (1_200_000, 0.10), (1_600_000, 0.15),
                  (2_000_000, 0.20), (2_400_000, 0.25), (None, 0.30)),
        # Section 87A: no tax when total income is within this, with marginal
        # relief just above it.
        'rebate_income_limit': 1_200_000,
        'cess': 0.04,
    },
}
IN_SLABS[2026] = {**IN_SLABS[2025], 'confirmed': False, 'based_on': 2025}

GSTIN = re.compile(r'^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$')

JURISDICTIONS = {
    'US': {
        'code': 'US',
        'name': 'United States',
        'currency': 'USD',
        'form': 'Schedule C',
        'line_label': 'Schedule C line',
        'fiscal_year_start_month': 1,
        'payment_name': 'estimated tax',
        'instalment_label': 'Q',
        # Combined self-employment + federal income tax. Deliberately a
        # conservative round number, always shown with the rate disclosed.
        'set_aside_rate': 0.30,
        'set_aside_label': 'Estimated federal tax set-aside',
        'disclaimer': (
            'Potential deductions identified from your records, mapped to '
            'Schedule C lines. Estimated at a flat 30% combined '
            'self-employment and federal income tax rate. This is an estimate '
            'for planning, not tax advice — confirm with a qualified tax '
            'professional before filing.'
        ),
        # US estimated-tax due dates, as (month, day) of the payment for each
        # quarter. Q4 is paid in January of the following year, which is the
        # one every first-time filer misses.
        'estimated_payment_due': (
            {'quarter': 1, 'month': 4, 'day': 15, 'covers': 'January – March'},
            {'quarter': 2, 'month': 6, 'day': 15, 'covers': 'April – May'},
            {'quarter': 3, 'month': 9, 'day': 15, 'covers': 'June – August'},
            {'quarter': 4, 'month': 1, 'day': 15, 'covers': 'September – December',
             'next_year': True},
        ),
        # Meals are 50% deductible under IRC §274(n); everything else in our
        # category set is ordinarily 100% deductible.
        'categories': {
            'Travel': {'line': '24a', 'label': 'Travel', 'deductible': 1.0},
            'Meals & Entertainment': {'line': '24b', 'label': 'Meals (50% limit)', 'deductible': 0.5},
            'Software & Subscriptions': {'line': '27a', 'label': 'Other expenses', 'deductible': 1.0},
            'Office Supplies': {'line': '22', 'label': 'Supplies', 'deductible': 1.0},
            'Marketing': {'line': '8', 'label': 'Advertising', 'deductible': 1.0},
            'Utilities': {'line': '25', 'label': 'Utilities', 'deductible': 1.0},
            'Professional Services': {'line': '17', 'label': 'Legal & professional services', 'deductible': 1.0},
            'Other': {'line': '27a', 'label': 'Other expenses', 'deductible': 1.0},
        },
        'default_category': 'Other',
    },
    'IN': {
        'code': 'IN',
        'name': 'India',
        'currency': 'INR',
        'form': 'ITR-3 / ITR-4',
        'line_label': 'P&L head',
        'fiscal_year_start_month': 4,
        'payment_name': 'advance tax',
        'instalment_label': 'Instalment ',
        # Not a flat rate: tax is computed from the slabs, and the effective
        # rate is reported with every estimate.
        'set_aside_rate': None,
        'set_aside_label': 'Estimated advance tax set-aside',
        'disclaimer': (
            'Estimated under the new tax regime from your bank deposits and '
            'receipts, before any TDS your clients have already deducted '
            '(check Form 26AS). Presumptive schemes under sections 44AD and '
            '44ADA are applied where your business qualifies. This is an '
            'estimate for planning, not tax advice — confirm with a Chartered '
            'Accountant before paying or filing.'
        ),
        # Advance tax: cumulative shares of the year's tax due by each date.
        # The fourth instalment falls in March of the following calendar year,
        # still inside the same fiscal year.
        'estimated_payment_due': (
            {'quarter': 1, 'month': 6, 'day': 15, 'covers': 'April – June', 'cumulative_share': 0.15},
            {'quarter': 2, 'month': 9, 'day': 15, 'covers': 'April – September', 'cumulative_share': 0.45},
            {'quarter': 3, 'month': 12, 'day': 15, 'covers': 'April – December', 'cumulative_share': 0.75},
            {'quarter': 4, 'month': 3, 'day': 15, 'covers': 'the full year', 'cumulative_share': 1.0,
             'next_year': True},
        ),
        # Presumptive taxpayers may pay the whole year's advance tax in one
        # instalment by 15 March.
        'presumptive_payment_due': (
            {'quarter': 4, 'month': 3, 'day': 15, 'covers': 'the full year', 'cumulative_share': 1.0,
             'next_year': True},
        ),
        'schemes': {
            # Professionals: half of gross receipts is deemed profit.
            'professional': {
                'section': '44ADA', 'deemed_profit': 0.50,
                'receipts_limit': 5_000_000, 'receipts_limit_digital': 7_500_000,
            },
            # Other businesses: 6% of receipts through banking channels (8% of
            # cash receipts) is deemed profit. Zeno sees bank receipts, so the
            # digital rate is the honest one to use, and it is disclosed.
            'business': {
                'section': '44AD', 'deemed_profit': 0.06, 'deemed_profit_cash': 0.08,
                'receipts_limit': 20_000_000, 'receipts_limit_digital': 30_000_000,
            },
        },
        # Flat rates for entities the slabs do not apply to. Companies with
        # turnover up to ₹400 crore pay 25%; LLPs and firms pay 30%.
        'entity_rates': {'private_limited': 0.25, 'opc': 0.25, 'llp': 0.30, 'partnership': 0.30},
        'gst': {
            'return_name': 'GSTR-3B',
            'return_due_day': 20,
            'registration_threshold_services': 2_000_000,
            'registration_threshold_goods': 4_000_000,
        },
        # Indian business expenses are ordinarily allowable in full when
        # incurred for the business; there is no meals limit. The heads are
        # those of the profit and loss account in ITR-3.
        'categories': {
            'Travel': {'line': 'Travelling & conveyance', 'label': 'Travelling & conveyance', 'deductible': 1.0},
            'Meals & Entertainment': {'line': 'Business promotion', 'label': 'Business promotion', 'deductible': 1.0},
            'Software & Subscriptions': {'line': 'Software & subscriptions', 'label': 'Software & subscriptions', 'deductible': 1.0},
            'Office Supplies': {'line': 'Office expenses', 'label': 'Office expenses', 'deductible': 1.0},
            'Marketing': {'line': 'Advertisement', 'label': 'Advertisement', 'deductible': 1.0},
            'Utilities': {'line': 'Electricity, phone & internet', 'label': 'Electricity, phone & internet', 'deductible': 1.0},
            'Professional Services': {'line': 'Legal & professional charges', 'label': 'Legal & professional charges', 'deductible': 1.0},
            'Other': {'line': 'Other expenses', 'label': 'Other expenses', 'deductible': 1.0},
        },
        'default_category': 'Other',
    },
}

DEFAULT_JURISDICTION = 'US'

# --- Back-compat aliases. Existing callers import these directly; they are
# the US layer's values and must not be treated as universal.
SCHEDULE_C_MAP = JURISDICTIONS['US']['categories']
DEFAULT_RULE = SCHEDULE_C_MAP['Other']
ASSUMED_TAX_RATE = JURISDICTIONS['US']['set_aside_rate']

SCHEME_PROFESSIONAL = 'professional'
SCHEME_BUSINESS = 'business'
SCHEME_REGULAR = 'regular'
SCHEME_FLAT = 'flat'

#: What a business says it does (BusinessProfile.nature) -> its scheme.
NATURE_TO_SCHEME = {'profession': SCHEME_PROFESSIONAL, 'business': SCHEME_BUSINESS}


def get_jurisdiction(code=DEFAULT_JURISDICTION):
    """Tax rules for a country code, falling back to the default."""
    return JURISDICTIONS.get((code or '').upper(), JURISDICTIONS[DEFAULT_JURISDICTION])


def jurisdiction_for(user_id):
    """The jurisdiction a customer's business is in, from what they told us."""
    from models import BusinessProfile

    if user_id is None:
        return DEFAULT_JURISDICTION
    profile = BusinessProfile.query.filter_by(user_id=user_id).first()
    code = (getattr(profile, 'country', None) or '').upper()
    return code if code in JURISDICTIONS else DEFAULT_JURISDICTION


def _resolve(user_id, jurisdiction):
    return get_jurisdiction(jurisdiction) if jurisdiction else get_jurisdiction(jurisdiction_for(user_id))


def rule_for_category(category, jurisdiction=DEFAULT_JURISDICTION):
    """Reporting rule for a category name (falls back to the catch-all)."""
    rules = get_jurisdiction(jurisdiction)
    return rules['categories'].get(
        category, rules['categories'][rules['default_category']]
    )


# --------------------------------------------------------------------------
# Tax years
# --------------------------------------------------------------------------

def tax_year_bounds(jurisdiction, year):
    """First and last day of a tax year.

    `year` is the calendar year the tax year starts in: 2026 is the calendar
    year 2026 in the US and FY 2026-27 (April 2026 to March 2027) in India.
    """
    start_month = get_jurisdiction(jurisdiction)['fiscal_year_start_month']
    start = date(year, start_month, 1)
    if start_month == 1:
        return start, date(year, 12, 31)
    return start, date(year + 1, start_month, 1) - timedelta(days=1)


def tax_year_label(jurisdiction, year):
    if get_jurisdiction(jurisdiction)['fiscal_year_start_month'] == 1:
        return str(year)
    return f'FY {year}-{str(year + 1)[-2:]}'


def tax_year_for(jurisdiction, on_date):
    """The tax year a date falls in, as the calendar year it starts in."""
    start_month = get_jurisdiction(jurisdiction)['fiscal_year_start_month']
    return on_date.year if on_date.month >= start_month else on_date.year - 1


def current_tax_year(jurisdiction, today=None):
    return tax_year_for(jurisdiction, today or date.today())


# --------------------------------------------------------------------------
# Deductions
# --------------------------------------------------------------------------

def compute_deductions(user_id, year=None, jurisdiction=None):
    """Potential deductions for a user's tax year, by category.

    Returns potential (not claimed) deductions and an estimated set-aside at
    a disclosed rate. Shared by /api/stats/deductions and the chat tools.
    """
    from sqlalchemy import func, or_
    from models import db, Receipt

    rules = _resolve(user_id, jurisdiction)
    year = year if year is not None else current_tax_year(rules['code'])
    year_start, year_end = tax_year_bounds(rules['code'], year)

    rows = db.session.query(
        Receipt.category,
        func.sum(Receipt.amount)
    ).filter(
        Receipt.user_id == user_id,
        Receipt.is_deleted == False,  # noqa: E712
        Receipt.transaction_date >= year_start,
        Receipt.transaction_date <= year_end,
        Receipt.amount.isnot(None)
    ).group_by(Receipt.category).all()

    categories = []
    total_expenses = 0.0
    potential_deductions = 0.0
    for category, spent in rows:
        spent = float(spent or 0)
        if spent <= 0:
            continue
        rule = rule_for_category(category, rules['code'])
        deductible = round(spent * rule['deductible'], 2)
        total_expenses += spent
        potential_deductions += deductible
        categories.append({
            'category': category or rules['default_category'],
            'reporting_line': rule['line'],
            'reporting_label': rule['label'],
            # Deprecated US-specific keys, kept so existing clients keep working.
            'schedule_c_line': rule['line'],
            'schedule_c_label': rule['label'],
            'spent': round(spent, 2),
            'deductible': deductible,
        })

    categories.sort(key=lambda c: c['deductible'], reverse=True)

    potential_deductions = round(potential_deductions, 2)
    # A flat-rate jurisdiction reports the set-aside on deductions alone, as
    # it always has. A slab jurisdiction cannot: what a deduction is worth
    # depends on income, so that number lives in compute_tax_estimate.
    flat_rate = rules['set_aside_rate']
    set_aside = round(potential_deductions * flat_rate, 2) if flat_rate else None

    # Receipts worth a second look: unverified extractions that came back
    # low-confidence or without an amount. Computed here rather than in the
    # route so the tax estimate sees the same number the dashboard does.
    needs_review_count = Receipt.query.filter(
        Receipt.user_id == user_id,
        Receipt.is_deleted.is_(False),
        Receipt.is_verified.is_(False),
        or_(
            Receipt.extraction_confidence < 0.7,
            Receipt.extraction_confidence.is_(None),
            Receipt.amount.is_(None),
            Receipt.amount == 0,
        ),
    ).count()

    result = {
        'year': year,
        'year_label': tax_year_label(rules['code'], year),
        'jurisdiction': rules['code'],
        'currency': rules['currency'],
        'form': rules['form'],
        'line_label': rules['line_label'],
        'needs_review_count': needs_review_count,
        'total_expenses': round(total_expenses, 2),

        # Careful language: potential, estimated, at a disclosed rate.
        'potential_deductions': potential_deductions,
        'estimated_tax_set_aside': set_aside,
        'set_aside_rate': flat_rate,
        'set_aside_label': rules['set_aside_label'],
        'disclaimer': rules['disclaimer'],

        # Deprecated aliases. Same numbers, older names. Do not use in new code
        # and do not surface these words in the UI — "savings" overclaims.
        'estimated_deductions': potential_deductions,
        'estimated_tax_savings': set_aside,
        'assumed_tax_rate': flat_rate,

        'categories': categories,
    }
    if rules['code'] == 'IN':
        result['gst'] = gst_input_credit(user_id, year_start, year_end)
    return result


def gst_input_credit(user_id, start, end):
    """GST paid on purchases from registered suppliers -- what could be claimed as input credit."""
    from models import Receipt

    receipts = Receipt.query.filter(
        Receipt.user_id == user_id,
        Receipt.is_deleted.is_(False),
        Receipt.transaction_date >= start,
        Receipt.transaction_date <= end,
        Receipt.tax_amount.isnot(None),
        Receipt.tax_amount > 0,
    ).all()
    with_gstin = [r for r in receipts if GSTIN.match((r.supplier_tax_id or '').upper())]
    return {
        'input_credit': round(sum(float(r.tax_amount) for r in with_gstin), 2),
        'invoices_with_gstin': len(with_gstin),
        'invoices_with_tax': len(receipts),
        'note': 'Only invoices that carry the supplier\'s GSTIN count towards input credit.',
    }


# --------------------------------------------------------------------------
# Deadlines
# --------------------------------------------------------------------------

def payment_schedule(jurisdiction, scheme=None):
    """The instalment schedule that applies to a business under a scheme."""
    rules = get_jurisdiction(jurisdiction)
    if scheme in (SCHEME_PROFESSIONAL, SCHEME_BUSINESS) and rules.get('presumptive_payment_due'):
        return rules['presumptive_payment_due']
    return rules.get('estimated_payment_due') or ()


def next_payment_due(today=None, jurisdiction=DEFAULT_JURISDICTION, scheme=None):
    """The next tax payment deadline, and how long there is to get ready.

    Returns None when the jurisdiction has no payment schedule.
    """
    rules = get_jurisdiction(jurisdiction)
    schedule = payment_schedule(rules['code'], scheme)
    if not schedule:
        return None

    today = today or date.today()

    upcoming = []
    for entry in schedule:
        # Each deadline can fall in this year or the next; check both so the
        # answer is right in late December as well as in June.
        for year in (today.year, today.year + 1):
            due = date(year, entry['month'], entry['day'])
            if due >= today:
                upcoming.append((due, entry))
                break

    if not upcoming:
        return None

    due, entry = min(upcoming, key=lambda pair: pair[0])
    return {
        'due_date': due.isoformat(),
        'days_away': (due - today).days,
        'quarter': entry['quarter'],
        'label': f"{rules['instalment_label']}{entry['quarter']}",
        'payment_name': rules['payment_name'],
        'covers': entry['covers'],
        'cumulative_share': entry.get('cumulative_share', entry['quarter'] / len(schedule)
                                      if len(schedule) else 1.0),
    }


# --------------------------------------------------------------------------
# The estimate
# --------------------------------------------------------------------------

def inr(amount):
    """₹12,00,000 -- rupees group in lakhs and crores, not thousands."""
    whole = f'{int(round(amount)):d}'
    if len(whole) <= 3:
        return f'₹{whole}'
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return '₹' + ','.join(groups + [tail])


def slab_tax(taxable, year, jurisdiction='IN'):
    """Income tax on a taxable amount from the slabs, with rebate and cess.

    Returns the tax and the working: which slabs were used, whether the
    year's slabs are confirmed, the rebate applied and the cess.
    """
    years = IN_SLABS if jurisdiction == 'IN' else {}
    if not years:
        return None
    key = year if year in years else max(y for y in years if y <= year) if any(y <= year for y in years) else min(years)
    table = years[key]

    taxable = max(float(taxable or 0), 0.0)
    tax, lower = 0.0, 0.0
    for upper, rate in table['slabs']:
        if upper is None or taxable > upper:
            span = (upper if upper is not None else taxable) - lower
            tax += max(span, 0) * rate
            lower = upper if upper is not None else taxable
            if upper is None:
                break
        else:
            tax += (taxable - lower) * rate
            break

    rebate = 0.0
    limit = table.get('rebate_income_limit')
    if limit and taxable <= limit:
        rebate = tax
    elif limit and tax > taxable - limit:
        # Marginal relief: tax can never exceed the income above the limit.
        rebate = tax - (taxable - limit)
    after_rebate = max(tax - rebate, 0.0)
    cess = round(after_rebate * table.get('cess', 0.0), 2)

    note = None
    if rebate and after_rebate == 0:
        note = f'Total income is within {inr(limit)}, so the rebate under section 87A brings the tax to nil.'
    elif rebate:
        note = 'Marginal relief applies: tax is limited to the income above the rebate limit.'
    return {
        'tax': round(after_rebate + cess, 2),
        'before_rebate': round(tax, 2),
        'rebate': round(rebate, 2),
        'cess': cess,
        'note': note,
        'slabs_year': table.get('based_on', key),
        'slabs_confirmed': bool(table.get('confirmed')),
    }


def scheme_for(rules, profile, gross_receipts):
    """Which scheme this business is taxed under, and why."""
    schemes = rules.get('schemes') or {}
    entity_rates = rules.get('entity_rates') or {}
    entity = getattr(profile, 'entity_type', None)
    nature = getattr(profile, 'nature', None)

    if entity in entity_rates:
        return {'scheme': SCHEME_FLAT, 'rate': entity_rates[entity], 'section': None,
                'reason': f'{entity.replace("_", " ").title()}s pay a flat rate.', 'assumed': False}
    if not schemes:
        return {'scheme': SCHEME_REGULAR, 'section': None, 'reason': None, 'assumed': False}

    kind = NATURE_TO_SCHEME.get(nature)
    assumed = kind is None
    kind = kind or SCHEME_PROFESSIONAL
    scheme = schemes[kind]
    # Everything Zeno sees came through a bank, which is what the higher
    # limit is for.
    limit = scheme['receipts_limit_digital']
    if gross_receipts > limit:
        return {
            'scheme': SCHEME_REGULAR, 'section': None, 'assumed': assumed,
            'reason': (f'Receipts are above the ₹{limit / 1e7:g} crore limit for section '
                       f'{scheme["section"]}, so profit is income minus expenses and books are required.'),
        }
    return {
        'scheme': kind, 'section': scheme['section'], 'deemed_profit': scheme['deemed_profit'],
        'assumed': assumed,
        'reason': (f'Under section {scheme["section"]}, {round(scheme["deemed_profit"] * 100)}% of '
                   f'receipts is deemed to be profit and no expense books are needed for tax.'
                   + (' Assumed professional services — tell Zeno what your business does to be sure.'
                      if assumed else '')),
    }


def compute_tax_estimate(user_id, year=None, jurisdiction=None, today=None):
    """What to set aside, from real income and real deductions.

    Reports the working, not just the answer. A customer who cannot see how a
    number was reached has no way to tell whether to trust it, and this one
    asks them to move money.

    Every figure is an estimate at a disclosed rate. Nothing here is a filing.
    """
    from models import BusinessProfile
    from utils.income import compute_income

    rules = _resolve(user_id, jurisdiction)
    year = year if year is not None else current_tax_year(rules['code'], today)
    income = compute_income(user_id, year, rules['code'])
    deductions = compute_deductions(user_id, year, rules['code'])

    deposits = income['business_income']
    deductible = deductions['potential_deductions']

    # Tax withheld by clients (utils/tds). Deposits arrive net of it, so
    # receipts are grossed back up before any scheme is applied, and the
    # credit comes off the tax at the end.
    tds = {'total': 0.0, 'amount_paid': 0.0, 'entries': []}
    if rules.get('schemes'):
        from utils.tds import credits_for

        tds = credits_for(user_id, year)
    gross = round(deposits + tds['total'], 2)
    actual_profit = round(gross - deductible, 2)

    profile = BusinessProfile.query.filter_by(user_id=user_id).first()
    scheme = scheme_for(rules, profile, gross)
    working = {}

    if scheme['scheme'] in (SCHEME_PROFESSIONAL, SCHEME_BUSINESS):
        taxable = round(gross * scheme['deemed_profit'], 2)
    else:
        taxable = actual_profit

    if rules['set_aside_rate'] is not None:
        # A loss is a loss: there is nothing to set aside, and pretending
        # otherwise would have someone reserve money against negative profit.
        set_aside = round(max(taxable, 0.0) * rules['set_aside_rate'], 2)
        rate = rules['set_aside_rate']
    elif scheme['scheme'] == SCHEME_FLAT:
        cess = (IN_SLABS.get(year) or IN_SLABS[max(IN_SLABS)]).get('cess', 0.0)
        set_aside = round(max(taxable, 0.0) * scheme['rate'] * (1 + cess), 2)
        rate = round(scheme['rate'] * (1 + cess), 4)
        working = {'flat_rate': scheme['rate'], 'cess': cess}
    else:
        working = slab_tax(taxable, year, rules['code']) or {}
        set_aside = working.get('tax', 0.0)
        rate = round(set_aside / taxable, 4) if taxable > 0 else 0.0

    estimated_tax = set_aside
    if tds['total']:
        # What is left to pay after what clients already deposited.
        set_aside = round(max(estimated_tax - tds['total'], 0.0), 2)

    result = {
        'year': year,
        'year_label': tax_year_label(rules['code'], year),
        'jurisdiction': rules['code'],
        'currency': rules['currency'],
        'form': rules['form'],
        'payment_name': rules['payment_name'],

        'business_income': deposits,
        'gross_receipts': gross,
        'potential_deductions': deductible,
        'estimated_net_profit': taxable,
        'actual_net_profit': actual_profit,
        'estimated_tax': estimated_tax,
        'tds_credit': tds['total'],
        'tds_expected': tds.get('expected', 0.0),
        'tds_entries': len(tds['entries']),
        'estimated_set_aside': set_aside,
        'set_aside_rate': rate,
        'rate_is_effective': rules['set_aside_rate'] is None,
        'scheme': scheme,
        'working': working,

        # How much of this rests on guesses the customer has not looked at.
        # Surfaced rather than buried: it is the honest measure of how much
        # the estimate can still move.
        'income_needs_review_count': income['needs_review_count'],
        'income_needs_review_amount': income['needs_review_amount'],
        'receipts_need_review_count': deductions.get('needs_review_count', 0),
        'income_excluded': income['excluded'],

        'next_payment_due': next_payment_due(today=today, jurisdiction=rules['code'],
                                             scheme=scheme['scheme']),
        'disclaimer': rules['disclaimer'],
    }
    if working.get('slabs_confirmed') is False:
        result['disclaimer'] += (
            f' Slabs for {tax_year_label(rules["code"], year)} have not been confirmed yet; '
            f'the {tax_year_label(rules["code"], working["slabs_year"])} slabs are used.'
        )
    if 'gst' in deductions:
        from utils.invoices import gst_output

        year_start, year_end = tax_year_bounds(rules['code'], year)
        output = gst_output(user_id, year_start, year_end)
        result['gst'] = {**deductions['gst'], 'registered': bool(getattr(profile, 'tax_registration', None)),
                         **rules['gst'],
                         'taxable_turnover': output['taxable_value'],
                         'output_tax': output['output_tax'],
                         'sales_invoices': output['invoices'],
                         'net_payable': round(max(output['output_tax'] - deductions['gst']['input_credit'], 0.0), 2)}
    return result
