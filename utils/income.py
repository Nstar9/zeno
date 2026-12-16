"""Classifying money coming in.

Finding deposits is easy. Knowing which ones are *business income* is the
whole problem, and getting it wrong is worse than not answering: every dollar
misclassified as income inflates the tax set-aside, and a customer who sets
aside money they do not owe stops trusting the number entirely.

So the rules here are deliberately conservative. Anything that looks like a
transfer between the customer's own accounts, a refund, or payroll from an
employer is kept *out* of business income until a human says otherwise, and
every classification carries a reason the customer can read.

Plaid's sign convention: a positive amount is money leaving the account, a
negative amount is money arriving. Only inflows are classified here.
"""

import re

#: What an inflow turns out to be.
INCOME = 'income'          # business revenue -- counts toward Schedule C
TRANSFER = 'transfer'      # the customer's own money moving between accounts
REFUND = 'refund'          # money back on a purchase; reduces expenses, not income
PAYROLL = 'payroll'        # W-2 wages -- taxed, but not self-employment income
OTHER = 'other'            # interest, tax refunds, loans, gifts, owner funding
EXPENSE = 'expense'        # an outflow; classified for completeness

FLOW_TYPES = (INCOME, TRANSFER, REFUND, PAYROLL, OTHER, EXPENSE)

#: Only INCOME feeds the tax estimate.
COUNTS_AS_BUSINESS_INCOME = (INCOME,)

SOURCE_RULE = 'rule'
SOURCE_USER = 'user'
# Tied to an invoice payment (utils/invoices). As final as the customer's
# word: the invoice says whose money it is.
SOURCE_INVOICE = 'invoice'


def _phrases(*words):
    return tuple(w.upper() for w in words)


# Order matters: the first rule that matches wins, and the exclusions come
# before the inclusions on purpose. We would rather ask about a real payment
# than silently count a transfer.
TRANSFER_PHRASES = _phrases(
    'transfer', 'xfer', 'online banking transfer', 'to savings', 'from savings',
    'to checking', 'from checking', 'internal transfer', 'account transfer',
    'payment thank you', 'credit card payment', 'autopay', 'auto pay',
    'card payment', 'e-payment', 'bill pay',
    # India: money moved between the customer's own accounts.
    'self', 'own account', 'own acct', 'fd closure', 'rd closure',
)

REFUND_PHRASES = _phrases(
    'refund', 'return', 'reversal', 'chargeback', 'credit adjustment',
    'returned purchase', 'merchandise credit',
)

#: Payroll providers. Wages are taxable, but they are withheld at source and
#: reported on a W-2 -- they are not Schedule C business income, and counting
#: them would roughly double a moonlighting freelancer's set-aside.
PAYROLL_PHRASES = _phrases(
    'adp', 'paychex', 'gusto', 'paycom', 'paylocity', 'trinet', 'justworks',
    'rippling', 'zenefits', 'payroll', 'salary', 'wages', 'dir dep payroll',
    # India
    'sal credit', 'keka', 'greythr', 'razorpayx payroll',
)

OTHER_PHRASES = _phrases(
    'interest', 'dividend', 'irs treas', 'tax ref', 'tax refund',
    'cashback', 'cash back', 'reward', 'rebate', 'atm deposit',
    'loan', 'sba', 'insurance claim', 'venmo cashout', 'gift',
    # India
    'int.pd', 'int pd', 'fd interest', 'itr refund', 'income tax refund', 'cash deposit',
)

#: Where a self-employed person's money actually arrives from. These are
#: signals, not proof -- a customer can always correct one.
INCOME_PHRASES = _phrases(
    'stripe', 'paddle', 'paypal', 'square', 'shopify', 'gumroad', 'lemonsqueezy',
    'upwork', 'fiverr', 'toptal', 'contra', 'deel', 'wise', 'payoneer',
    'invoice', 'payment from', 'client payment', 'consulting', 'services rendered',
    'ach credit', 'remote deposit', 'zelle from', 'quickbooks payments',
    # India: payment gateways and inward remittances a client would use.
    'razorpay', 'cashfree', 'payu', 'instamojo', 'ccavenue', 'neft cr', 'rtgs cr',
    'inward remittance', 'inw rem', 'firc',
)


def _haystack(transaction):
    parts = [
        getattr(transaction, 'merchant_name', None) or '',
        getattr(transaction, 'name', None) or '',
    ]
    return ' '.join(parts).upper()


def _matches(haystack, phrases):
    for phrase in phrases:
        # Word-ish boundary so "interest" does not match "INTERESTING CO".
        if re.search(rf'(?<![A-Z0-9]){re.escape(phrase)}(?![A-Z0-9])', haystack):
            return phrase
    return None


def classify_flow(transaction, counterpart_amounts=()):
    """What kind of money movement this is, and why.

    Returns (flow_type, confidence, reason). The reason is written to be shown
    to the customer -- it is the "why does Zeno think this?" answer.

    `counterpart_amounts` is the set of outflow amounts seen within a few days
    across the customer's accounts. A deposit that exactly mirrors a withdrawal
    is almost always the customer moving their own money.
    """
    amount = float(getattr(transaction, 'amount', 0) or 0)

    if amount > 0:
        return EXPENSE, 1.0, 'Money leaving the account.'

    inflow = abs(amount)
    haystack = _haystack(transaction)

    # A named payment platform outranks the word "transfer". A Stripe payout
    # arrives on a statement as "STRIPE TRANSFER" and a PayPal one as "PAYPAL
    # TRANSFER" -- reading those as internal transfers would silently erase a
    # freelancer's entire income.
    platform = _matches(haystack, INCOME_PHRASES)

    hit = _matches(haystack, TRANSFER_PHRASES)
    if hit and not platform:
        return TRANSFER, 0.9, f'Looks like a transfer between your own accounts ("{hit.lower()}").'

    if not platform and round(inflow, 2) in {round(a, 2) for a in counterpart_amounts}:
        return (
            TRANSFER, 0.75,
            'Matches a withdrawal of the same amount a few days either side, '
            'so this is probably your own money moving between accounts.',
        )

    hit = _matches(haystack, REFUND_PHRASES)
    if hit:
        return REFUND, 0.85, 'Looks like a refund. Refunds reduce an expense rather than add income.'

    hit = _matches(haystack, PAYROLL_PHRASES)
    if hit:
        return (
            PAYROLL, 0.85,
            'Looks like payroll from an employer. Wages are taxed, but they are '
            'not self-employment income, so they stay out of your Schedule C.',
        )

    hit = _matches(haystack, OTHER_PHRASES)
    if hit:
        return OTHER, 0.7, f'Looks like {hit.lower()} rather than business income.'

    if platform:
        return INCOME, 0.8, f'Looks like a client or platform payment ("{platform.lower()}").'

    # An unexplained deposit. Treated as income, because for a self-employed
    # person that is the common case -- but at low confidence, so it shows up
    # in the review queue and the customer gets the last word.
    return INCOME, 0.4, 'Money in that Zeno could not identify. Worth a look.'


def classify_user_transactions(user_id, transactions=None):
    """Classify every unreviewed transaction for a user.

    A transaction a human has classified is never re-classified. That is the
    same rule the extraction pipeline follows, and it is what makes this safe
    to re-run after every bank sync.
    """
    from models import db, BankTransaction

    if transactions is None:
        transactions = BankTransaction.query.filter_by(user_id=user_id).all()

    # Outflow amounts, used to spot a deposit mirroring a withdrawal.
    outflows = [float(t.amount) for t in transactions if float(t.amount or 0) > 0]

    from utils.ledger import ACTOR_RULE, actor

    from utils.close import closed_ranges, in_closed_range

    # A closed month's classifications were reviewed and signed off. A rule
    # change later must not quietly rewrite them -- and would trip the period
    # lock if it tried, failing the whole run for every open month too.
    locked = closed_ranges(user_id)

    changed = 0
    for txn in transactions:
        if txn.flow_source in (SOURCE_USER, SOURCE_INVOICE):
            continue  # a person decided, or an invoice settled it; leave it alone
        if in_closed_range(locked, txn.date):
            continue

        nearby = [
            amount for amount, other in ((float(t.amount), t) for t in transactions)
            if amount > 0 and other.date and txn.date
            and abs((other.date - txn.date).days) <= 3
        ]
        flow_type, confidence, reason = classify_flow(txn, nearby or outflows)

        if (txn.flow_type, txn.flow_reason) != (flow_type, reason):
            changed += 1
        # A rule, not a model: the distinction matters when someone asks why
        # a deposit was excluded from income.
        with actor(ACTOR_RULE, actor_id='income-classifier',
                   detail={'confidence': round(confidence, 2)}, reason=reason):
            txn.flow_type = flow_type
            txn.flow_confidence = round(confidence, 2)
            txn.flow_reason = reason
            txn.flow_source = SOURCE_RULE

    db.session.commit()
    return changed


def set_flow_type(transaction, flow_type):
    """Record a customer's own decision about a transaction.

    Marks the source as the user, which stops any future sync from
    reclassifying it.
    """
    if flow_type not in FLOW_TYPES:
        raise ValueError(f'unknown flow type: {flow_type!r}')

    transaction.flow_type = flow_type
    transaction.flow_source = SOURCE_USER
    transaction.flow_confidence = 1.0
    transaction.flow_reason = 'You told Zeno what this is.'
    return transaction


def compute_income(user_id, year=None, jurisdiction=None):
    """Business income for a tax year, with what is still uncertain.

    Deliberately reports three numbers rather than one: what counts, what was
    excluded and why, and how much is low-confidence enough to be worth the
    customer's attention. A single total would hide exactly the thing that
    makes the estimate wrong.

    The year is a tax year in the customer's jurisdiction: calendar in the
    US, April to March in India (utils/tax.tax_year_bounds).
    """
    from models import BankTransaction
    from utils.tax import current_tax_year, jurisdiction_for, tax_year_bounds, tax_year_label

    jurisdiction = jurisdiction or jurisdiction_for(user_id)
    year = year if year is not None else current_tax_year(jurisdiction)
    start, end = tax_year_bounds(jurisdiction, year)

    rows = BankTransaction.query.filter(
        BankTransaction.user_id == user_id,
        BankTransaction.date >= start,
        BankTransaction.date <= end,
        BankTransaction.amount < 0,
    ).all()

    total = 0.0
    needs_review = []
    excluded = {}

    for txn in rows:
        inflow = abs(float(txn.amount or 0))
        flow_type = txn.flow_type or INCOME

        if flow_type in COUNTS_AS_BUSINESS_INCOME:
            total += inflow
            confidence = float(txn.flow_confidence or 0)
            if txn.flow_source != SOURCE_USER and confidence < 0.7:
                needs_review.append({
                    'id': str(txn.id),
                    'name': txn.merchant_name or txn.name,
                    'amount': round(inflow, 2),
                    'date': txn.date.isoformat() if txn.date else None,
                    'flow_type': flow_type,
                    'confidence': confidence,
                    'reason': txn.flow_reason,
                })
        else:
            bucket = excluded.setdefault(flow_type, {'count': 0, 'amount': 0.0})
            bucket['count'] += 1
            bucket['amount'] = round(bucket['amount'] + inflow, 2)

    needs_review.sort(key=lambda r: r['amount'], reverse=True)

    return {
        'year': year,
        'year_label': tax_year_label(jurisdiction, year),
        'jurisdiction': jurisdiction,
        'business_income': round(total, 2),
        'needs_review_count': len(needs_review),
        'needs_review_amount': round(sum(r['amount'] for r in needs_review), 2),
        'needs_review': needs_review[:50],
        'excluded': excluded,
    }
