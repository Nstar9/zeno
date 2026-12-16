"""What a new customer still needs to do to see something true about their money.

The Operating Note says Zeno becomes essential at the conversion moment --
"Zeno identified $7,850 in potential deductions." That number already works.
What was missing is the path to it: a new account landed on an empty dashboard
with every feature available and nothing suggesting where to start.

Two decisions worth stating.

**State is derived, never stored.** There is no `onboarding_completed` flag,
because a flag can disagree with reality -- someone deletes their receipts, or
a step is added later, and the flag says done while the dashboard is empty.
Counting what actually exists is always right, costs three indexed queries,
and needs no migration.

**Steps describe outcomes, not clicks.** "See what you can deduct" is a step;
"click the upload button" is not. A customer who imported a statement instead
of scanning receipts has finished the same step by a different route, and the
checklist should agree with them.
"""

from datetime import datetime


def _counts(user_id):
    from models import BankTransaction, Receipt

    return {
        'receipts': Receipt.query.filter(
            Receipt.user_id == user_id, Receipt.is_deleted.is_(False)
        ).count(),
        'reading': Receipt.query.filter(
            Receipt.user_id == user_id,
            Receipt.is_deleted.is_(False),
            Receipt.processing_status.in_(('pending', 'processing')),
        ).count(),
        'transactions': BankTransaction.query.filter_by(user_id=user_id).count(),
    }


def get_status(user, year=None):
    """The onboarding checklist for one customer, derived from their data."""
    from utils.income import compute_income
    from utils.plan_limits import TAX, has_tier
    from utils.tax import compute_deductions

    from utils.tax import current_tax_year, jurisdiction_for

    year = year or current_tax_year(jurisdiction_for(user.id))
    counts = _counts(user.id)
    deductions = compute_deductions(user.id, year)
    is_paid = has_tier(user, TAX)

    # Income only matters once there is something to compute it from, and the
    # query is not free, so it is skipped for an account with no bank data.
    income = (
        compute_income(user.id, year)
        if counts['transactions']
        else {'business_income': 0.0, 'needs_review_count': 0}
    )

    has_spending = counts['receipts'] > 0 or counts['transactions'] > 0
    has_deductions = deductions['potential_deductions'] > 0
    has_income = income['business_income'] > 0

    steps = [
        {
            'id': 'add_spending',
            'title': 'Add what you have spent',
            'detail': 'Scan a receipt, or import a bank statement.',
            'done': has_spending,
            'action': 'add_spending',
        },
        {
            'id': 'see_deductions',
            'title': 'See what you might deduct',
            # Honest about the in-between state: data is in, Zeno is still
            # reading it. Without this the step looks stuck rather than busy.
            'detail': (
                'Zeno is reading your receipts now.' if counts['reading']
                else 'Zeno maps your spending to Schedule C lines.'
            ),
            'done': has_deductions,
            'blocked_on': 'add_spending' if not has_spending else None,
            'action': 'view_deductions',
            'value': deductions['potential_deductions'],
        },
        {
            'id': 'add_income',
            'title': 'Add your income',
            'detail': (
                'Connect a bank or import a statement, and Zeno works out '
                'what to set aside for tax.'
            ),
            'done': has_income,
            'action': 'add_income',
            # Stated rather than hidden: a free user should know this exists
            # and what it costs before they invest time in it.
            'requires_plan': None if is_paid else 'tax',
        },
    ]

    completed = sum(1 for s in steps if s['done'])

    return {
        'year': year,
        'complete': completed == len(steps),
        'completed_steps': completed,
        'total_steps': len(steps),
        'steps': steps,

        # Everything the welcome screen needs to show a real number without a
        # second round trip.
        'receipt_count': counts['receipts'],
        'receipts_reading': counts['reading'],
        'transaction_count': counts['transactions'],
        'potential_deductions': deductions['potential_deductions'],
        'estimated_tax_set_aside': deductions['estimated_tax_set_aside'],
        'business_income': income['business_income'],
        'is_paid': is_paid,

        # The first genuinely true thing Zeno can tell this person. None until
        # there is one -- an invented headline is worse than no headline.
        'headline': _headline(deductions, income, counts, is_paid),
    }


def _headline(deductions, income, counts, is_paid):
    """One sentence, or nothing.

    Never fabricated: if Zeno has not worked something out yet, this returns
    None and the interface says what is happening instead of inventing a
    milestone.
    """
    if deductions['potential_deductions'] <= 0:
        if counts['reading']:
            return {
                'kind': 'reading',
                'text': f"Reading {counts['reading']} receipt"
                        f"{'s' if counts['reading'] != 1 else ''}…",
            }
        return None

    if income['business_income'] > 0 and is_paid:
        return {
            'kind': 'set_aside',
            'text': 'Based on your income and deductions, set aside',
            'amount': round(
                max(income['business_income'] - deductions['potential_deductions'], 0)
                * deductions['set_aside_rate'], 2
            ),
        }

    return {
        'kind': 'deductions',
        'text': 'Zeno found in potential deductions',
        'amount': deductions['potential_deductions'],
    }
