"""Recurring-charge detection over synced bank transactions.

Groups a user's bank charges by normalized merchant and looks for a
regular cadence (weekly / monthly / yearly) with stable amounts. Backs
GET /api/bank/subscriptions and the Ask Zeno get_subscriptions tool.
"""

import re
from collections import defaultdict
from statistics import median

from models import BankTransaction

# (cadence label, min gap days, max gap days, periods per year)
CADENCES = [
    ('weekly', 5, 9, 52),
    ('monthly', 25, 35, 12),
    ('yearly', 340, 390, 1),
]

MIN_OCCURRENCES = 2
# Charges count as "the same amount" if within 20% of the median;
# usage-based bills (rideshare, groceries) vary more than that.
AMOUNT_TOLERANCE = 0.20


def _normalize_merchant(txn):
    name = (txn.merchant_name or txn.name or '').lower().strip()
    # Strip trailing reference numbers and dates the bank appends
    name = re.sub(r'[#*]?\d{3,}.*$', '', name).strip(' -*#')
    return name


def _cadence_for_gaps(gaps):
    """Return the cadence whose window contains the median gap, or None."""
    if not gaps:
        return None
    mid = median(gaps)
    for label, lo, hi, per_year in CADENCES:
        if lo <= mid <= hi and all(lo - 3 <= g <= hi + 3 for g in gaps):
            return label, per_year
    return None


def detect_subscriptions(user_id):
    """Return a list of likely recurring charges for a user.

    Each entry: merchant, cadence, amount (median), occurrences,
    last_charged (ISO date), estimated_yearly cost.
    """
    txns = BankTransaction.query.filter(
        BankTransaction.user_id == user_id,
        BankTransaction.amount > 0,
        BankTransaction.pending == False,  # noqa: E712
    ).order_by(BankTransaction.date.asc()).all()

    groups = defaultdict(list)
    for t in txns:
        key = _normalize_merchant(t)
        if key:
            groups[key].append(t)

    subscriptions = []
    for merchant, charges in groups.items():
        if len(charges) < MIN_OCCURRENCES:
            continue

        amounts = [float(t.amount) for t in charges]
        mid_amount = median(amounts)
        if mid_amount <= 0:
            continue
        if any(abs(a - mid_amount) / mid_amount > AMOUNT_TOLERANCE for a in amounts):
            continue

        gaps = [
            (charges[i].date - charges[i - 1].date).days
            for i in range(1, len(charges))
        ]
        cadence = _cadence_for_gaps(gaps)
        if not cadence:
            continue

        label, per_year = cadence
        display_name = charges[-1].merchant_name or charges[-1].name or merchant
        subscriptions.append({
            'merchant': display_name,
            'cadence': label,
            'amount': round(mid_amount, 2),
            'occurrences': len(charges),
            'last_charged': charges[-1].date.isoformat(),
            'estimated_yearly': round(mid_amount * per_year, 2),
        })

    subscriptions.sort(key=lambda s: s['estimated_yearly'], reverse=True)
    return subscriptions
