"""Who Zeno Books is for.

A monthly close priced at $199 only works if the close is small and regular
enough for agents and one reviewer to do well. Taking on a business the
service cannot do well is worse than turning it away: the books come back
wrong, and a wrong close is a failure the customer pays for and trusts.

So Zeno Books is, today, for:

  * a US sole proprietor or single-member LLC -- one Schedule C, one person
    making the decisions;
  * with no employees -- payroll and its filings are a different job;
  * with no inventory -- cost of goods sold is a different job too;
  * in one currency -- US dollars;
  * with up to about 300 transactions a month.

Two kinds of evidence, used differently:

**What the business tells us** (the profile) decides eligibility. It gates
Books checkout and Books pilots. A founder may override it for a pilot, with a
written reason that stays on the grant.

**What the data shows** (volume, currencies, payments to payroll providers)
is a flag, never a gate. Data is noisy -- a freelancer paying a one-off
contractor through a payroll app is not a business with employees -- so a
flag goes to the reviewer and the founder as something to talk about, not to
a checkout page as a refusal.
"""

import re
from datetime import date, datetime

#: value -> (label, countries it is offered in; None means everywhere)
ENTITY_TYPES = {
    'sole_proprietor': ('Sole proprietor', None),
    'single_member_llc': ('Single-member LLC', ('US',)),
    'multi_member_llc': ('Multi-member LLC', ('US',)),
    'partnership': ('Partnership', None),
    's_corp': ('S corporation', ('US',)),
    'c_corp': ('C corporation', ('US',)),
    'llp': ('LLP', ('IN',)),
    'private_limited': ('Private limited company', ('IN',)),
    'opc': ('One person company', ('IN',)),
    'other': ('Something else', None),
}
#: What the same choice is called where the customer is.
ENTITY_LABELS = {'IN': {'sole_proprietor': 'Proprietorship (an individual)'}}

NATURES = {
    'profession': 'Professional services — consulting, design, software, legal, medical, writing',
    'business': 'Trading, manufacturing, retail, food, or another business',
}

BOOKS_ENTITIES = ('sole_proprietor', 'single_member_llc')
BOOKS_COUNTRIES = ('US', 'IN')
#: The one currency Books keeps, per supported country.
BOOKS_CURRENCY = {'US': 'USD', 'IN': 'INR'}
MAX_MONTHLY_TRANSACTIONS = 300
#: Full months of history read when looking for flags.
OBSERVED_MONTHS = 3

RULES_BY_COUNTRY = {
    'US': (
        'A US sole proprietor or single-member LLC',
        'No employees',
        'No inventory',
        'One currency: US dollars',
        f'Up to about {MAX_MONTHLY_TRANSACTIONS} transactions a month',
    ),
    'IN': (
        'A proprietorship — an individual running the business',
        'No employees on payroll',
        'No inventory',
        'One currency: Indian rupees',
        f'Up to about {MAX_MONTHLY_TRANSACTIONS} transactions a month',
    ),
}
RULES = RULES_BY_COUNTRY['US']


def rules_for(country):
    return RULES_BY_COUNTRY.get((country or '').upper(), RULES_BY_COUNTRY['US'])


def entity_types_for(country):
    country = (country or '').upper()
    labels = ENTITY_LABELS.get(country, {})
    return [
        {'value': value, 'label': labels.get(value, label)}
        for value, (label, countries) in ENTITY_TYPES.items()
        if countries is None or country in countries
    ]

STATUS_ELIGIBLE = 'eligible'
STATUS_NOT_ELIGIBLE = 'not_eligible'
STATUS_UNKNOWN = 'unknown'


class EligibilityError(Exception):
    """A profile answer that is not usable. Message is safe to show the customer."""


def _reason(code, message):
    return {'code': code, 'message': message}


# --------------------------------------------------------------------------
# What the business tells us
# --------------------------------------------------------------------------

def _yes_no(payload, key, question):
    value = payload.get(key)
    if not isinstance(value, bool):
        raise EligibilityError(f'Answer yes or no: {question}')
    return value


def validate_profile(payload):
    payload = payload or {}
    entity = str(payload.get('entity_type') or '').strip()
    if entity not in ENTITY_TYPES:
        raise EligibilityError('Choose how your business is set up.')
    country = str(payload.get('country') or '').strip().upper()
    if not re.fullmatch(r'[A-Z]{2}', country):
        raise EligibilityError('Choose the country your business is registered in.')
    currency = str(payload.get('primary_currency') or '').strip().upper()
    if not re.fullmatch(r'[A-Z]{3}', currency):
        raise EligibilityError('Choose the currency most of your money is in.')
    nature = payload.get('nature') or None
    if nature is not None and nature not in NATURES:
        raise EligibilityError('Choose what your business does.')
    registration = re.sub(r'[^A-Z0-9]', '', str(payload.get('tax_registration') or '').upper()) or None
    if registration and country == 'IN':
        from utils.tax import GSTIN

        if not GSTIN.match(registration):
            raise EligibilityError('That does not look like a GSTIN. It has 15 characters, like 27ABCDE1234F1Z5.')
    # What goes on the business's invoices (utils/invoices). All optional;
    # the GST state is read off the GSTIN when it is not given.
    state = str(payload.get('state_code') or '').strip() or None
    if country == 'IN':
        from utils.invoices import IN_STATES

        if not state and registration:
            state = registration[:2]
        if state and state not in IN_STATES:
            raise EligibilityError('Choose the state your business is registered in.')
        if registration and state and registration[:2] != state:
            raise EligibilityError('The GSTIN says a different state. Its first two digits are the state code.')
    else:
        state = None
    upi = re.sub(r'\s+', '', str(payload.get('upi_id') or '')) or None
    if upi and not re.fullmatch(r'[A-Za-z0-9.\-_]{2,}@[A-Za-z]{2,}', upi):
        raise EligibilityError('That does not look like a UPI id. It looks like name@bank.')

    return {
        'entity_type': entity,
        'country': country,
        'primary_currency': currency,
        'has_employees': _yes_no(payload, 'has_employees', 'do you have employees?'),
        'holds_inventory': _yes_no(payload, 'holds_inventory', 'do you hold inventory?'),
        'multiple_currencies': _yes_no(payload, 'multiple_currencies', 'do you work in more than one currency?'),
        'nature': nature,
        'tax_registration': registration[:32] if registration else None,
        'business_name': re.sub(r'\s+', ' ', str(payload.get('business_name') or '')).strip()[:255] or None,
        'address': str(payload.get('address') or '').strip()[:1000] or None,
        'state_code': state,
        'upi_id': upi[:100] if upi else None,
    }


def save_profile(user, payload, now=None):
    from models import db, BusinessProfile

    now = now or datetime.utcnow()
    answers = validate_profile(payload)
    profile = BusinessProfile.query.filter_by(user_id=user.id).first()
    if profile is None:
        profile = BusinessProfile(user_id=user.id, answered_at=now)
        db.session.add(profile)
    for field, value in answers.items():
        setattr(profile, field, value)
    profile.updated_at = now
    db.session.commit()
    return profile


def declared_reasons(profile):
    """Why a business is not a Zeno Books fit, from its own answers. Empty means it is."""
    if profile is None:
        return [_reason('not_answered', 'Tell us a little about your business first.')]

    reasons = []
    if profile.entity_type not in BOOKS_ENTITIES:
        label = ENTITY_TYPES.get(profile.entity_type, ('business like yours', None))[0].lower()
        reasons.append(_reason(
            'entity',
            f'Zeno Books is for sole proprietors (and single-member LLCs in the US). A {label} files a '
            'different return, and needs a bookkeeper who prepares those.',
        ))
    if profile.country not in BOOKS_COUNTRIES:
        reasons.append(_reason('country', 'Zeno Books closes the books of businesses in the United States and India today.'))
    if profile.has_employees:
        reasons.append(_reason(
            'employees',
            'Zeno Books does not run payroll. A business with employees needs payroll and its '
            'tax filings handled alongside the books.',
        ))
    if profile.holds_inventory:
        reasons.append(_reason('inventory', 'Zeno Books does not track inventory or cost of goods sold yet.'))
    expected = BOOKS_CURRENCY.get(profile.country)
    if profile.multiple_currencies or (expected and profile.primary_currency != expected):
        name = {'USD': 'US dollars', 'INR': 'Indian rupees'}.get(expected, expected or 'one currency')
        reasons.append(_reason('currency', f'Zeno Books keeps books in one currency: {name}.'))
    return reasons


def declared_status(profile):
    if profile is None:
        return STATUS_UNKNOWN
    return STATUS_ELIGIBLE if not declared_reasons(profile) else STATUS_NOT_ELIGIBLE


# --------------------------------------------------------------------------
# What the data shows
# --------------------------------------------------------------------------

def _month_start(d, back=0):
    year, month = d.year, d.month - back
    while month < 1:
        month += 12
        year -= 1
    return date(year, month, 1)


def observe(user_id, today=None):
    """The last full months of activity, reduced to what eligibility cares about."""
    from models import BankTransaction, Receipt
    from utils.income import PAYROLL_PHRASES, _haystack, _matches

    today = today or date.today()
    starts = [_month_start(today, back) for back in range(OBSERVED_MONTHS, 0, -1)]
    window_start, window_end = starts[0], _month_start(today)

    transactions = BankTransaction.query.filter(
        BankTransaction.user_id == user_id,
        BankTransaction.date >= window_start,
        BankTransaction.date < window_end,
        BankTransaction.pending.is_(False),
    ).all()
    receipts = Receipt.query.filter(
        Receipt.user_id == user_id,
        Receipt.is_deleted.is_(False),
        Receipt.transaction_date >= window_start,
        Receipt.transaction_date < window_end,
    ).all()

    months = []
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else window_end
        bank = sum(1 for t in transactions if start <= t.date < end)
        documents = sum(1 for r in receipts if start <= r.transaction_date < end)
        # Whichever record is fuller. A business with no bank connected still
        # has a volume, and counting both would double every matched charge.
        months.append({'month': start.strftime('%Y-%m'), 'transactions': max(bank, documents)})

    currencies = sorted(
        {(t.iso_currency or 'USD').upper() for t in transactions}
        | {(r.currency or 'USD').upper() for r in receipts}
    )
    payroll = sum(
        1 for t in transactions
        if float(t.amount or 0) > 0 and _matches(_haystack(t), PAYROLL_PHRASES)
    )
    return {
        'months': months,
        'average_monthly_transactions': round(sum(m['transactions'] for m in months) / len(months)),
        'currencies': currencies,
        'payroll_payments': payroll,
    }


def observed_flags(observed):
    """Signs in the data that a business may have outgrown Zeno Books. Never a refusal."""
    if not observed:
        return []
    flags = []
    average = observed['average_monthly_transactions']
    if average > MAX_MONTHLY_TRANSACTIONS:
        flags.append(_reason(
            'volume',
            f'About {average} transactions a month recently; Zeno Books is sized for up to '
            f'{MAX_MONTHLY_TRANSACTIONS}.',
        ))
    if len(observed['currencies']) > 1:
        flags.append(_reason(
            'currencies',
            f'Money in {", ".join(observed["currencies"])}; Zeno Books keeps one currency.',
        ))
    if observed['payroll_payments']:
        n = observed['payroll_payments']
        flags.append(_reason(
            'payroll',
            f'{n} payment{"s" if n != 1 else ""} to a payroll provider, so this business may have employees.',
        ))
    return flags


def books_fit(user, today=None, observe_data=True):
    """Everything known about whether Zeno Books fits this business."""
    from models import BusinessProfile

    profile = BusinessProfile.query.filter_by(user_id=user.id).first()
    observed = observe(user.id, today) if observe_data else None
    status = declared_status(profile)
    country = getattr(profile, 'country', None) or 'US'
    return {
        'status': status,
        'eligible': status == STATUS_ELIGIBLE,
        'reasons': declared_reasons(profile) if status != STATUS_ELIGIBLE else [],
        'flags': observed_flags(observed),
        'profile': profile.to_dict() if profile else None,
        'observed': observed,
        'rules': list(rules_for(country)),
        'rules_by_country': {code: list(rules) for code, rules in RULES_BY_COUNTRY.items()},
        'countries': list(BOOKS_COUNTRIES),
        'entity_types': entity_types_for(country),
        'entity_types_by_country': {code: entity_types_for(code) for code in BOOKS_COUNTRIES},
        'natures': [{'value': k, 'label': v} for k, v in NATURES.items()],
    }
