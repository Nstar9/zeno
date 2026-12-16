"""How a predicted field is judged correct.

The comparison rule per field is the design. Get it wrong and the score is
either meaninglessly harsh or flattering, and either way you cannot act on it.

    amount    Exact to the cent. Money is not approximately right, and a
              deduction that is a penny out is a deduction someone has to fix.
    date      Exact. A date one day out lands in the wrong month and, four
              times a year, the wrong tax quarter -- a wrong number on the
              page that tells someone what to pay.
    category  Exact against our own list. There is no partial credit for
              "Travel" when the answer is "Meals"; it maps to a different
              Schedule C line.
    vendor    Normalised, then fuzzy. "BLUE BOTTLE COFFEE #12", "Blue Bottle
              Coffee" and "Blue Bottle" are the same merchant to a human and
              scoring them as failures would hide the fields that actually
              matter behind noise.

Everything here is pure: no model calls, no database, no network. That is
what lets the harness be tested.
"""

import re
import unicodedata
from datetime import date as date_cls, datetime

#: Vendor similarity above this counts as correct. Chosen so that a store
#: number or a legal suffix does not fail a match, while a genuinely different
#: merchant does.
VENDOR_MATCH_THRESHOLD = 0.82

#: Noise that appears in merchant strings on receipts and card statements and
#: means nothing for identity.
_VENDOR_NOISE = (
    r'\b(inc|llc|ltd|limited|corp|corporation|co|company|plc|gmbh|pvt|pte)\b',
    r'\b(store|shop|location|branch)\s*#?\s*\d+\b',
    r'#\s*\d+',
    r'\b\d{3,}\b',            # store numbers, phone fragments, transaction ids
    r'\b(pos|purchase|payment|debit|card)\b',
)


def normalize_vendor(value):
    """Reduce a merchant string to what identifies it."""
    if not value:
        return ''
    text = unicodedata.normalize('NFKD', str(value)).encode('ascii', 'ignore').decode()
    text = text.lower()
    for pattern in _VENDOR_NOISE:
        text = re.sub(pattern, ' ', text)
    text = re.sub(r'[^a-z0-9 ]', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


def vendor_similarity(predicted, expected):
    """0.0-1.0. Token overlap, not edit distance.

    Edit distance would call "Blue Bottle" and "Blue Bottle Coffee" quite
    different because of the length gap, when they are the same shop. What
    matters is whether the identifying words agree.
    """
    left, right = normalize_vendor(predicted), normalize_vendor(expected)
    if not left or not right:
        return 1.0 if left == right else 0.0
    if left == right:
        return 1.0

    left_tokens, right_tokens = set(left.split()), set(right.split())
    shared = left_tokens & right_tokens
    if not shared:
        return 0.0

    # Against the smaller side, so a prediction that adds detail ("Blue Bottle
    # Coffee San Francisco") still matches the shorter truth.
    return len(shared) / min(len(left_tokens), len(right_tokens))


def _to_date(value):
    if isinstance(value, date_cls) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    if not value:
        return None
    try:
        return datetime.strptime(str(value)[:10], '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return None


def _to_amount(value):
    if value in (None, ''):
        return None
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def compare_field(field, predicted, expected):
    """(correct, detail) for one field.

    A field the corpus does not label is skipped, never counted as correct --
    otherwise a sparse corpus inflates the score.
    """
    if expected in (None, ''):
        return None, 'not labelled'

    if field in ('amount', 'tax_amount'):
        left, right = _to_amount(predicted), _to_amount(expected)
        return left is not None and left == right, f'{left} vs {right}'

    if field == 'date':
        left, right = _to_date(predicted), _to_date(expected)
        return left is not None and left == right, f'{left} vs {right}'

    if field == 'vendor':
        score = vendor_similarity(predicted, expected)
        return score >= VENDOR_MATCH_THRESHOLD, f'{score:.2f} similarity'

    if field == 'currency':
        left = (predicted or '').strip().upper()
        right = (expected or '').strip().upper()
        return left == right, f'{left} vs {right}'

    left = (str(predicted or '')).strip().lower()
    right = (str(expected or '')).strip().lower()
    return left == right, f'{left!r} vs {right!r}'


def calibration_buckets(results, edges=(0.0, 0.5, 0.7, 0.9, 1.01)):
    """Is a claimed confidence of 0.9 right about 90% of the time?

    This is the half of the report that changes decisions. Accuracy tells you
    how good extraction is; calibration tells you whether the confidence score
    can be trusted to route work -- which is what the review queue thresholds
    and any cheap-model-first routing depend on. An overconfident model sends
    wrong receipts straight through without review.
    """
    buckets = []
    for low, high in zip(edges, edges[1:]):
        in_range = [
            r for r in results
            if r.get('confidence') is not None and low <= r['confidence'] < high
        ]
        if not in_range:
            continue
        correct = sum(1 for r in in_range if r['all_correct'])
        claimed = sum(r['confidence'] for r in in_range) / len(in_range)
        actual = correct / len(in_range)
        buckets.append({
            'range': f'{low:.1f}-{min(high, 1.0):.1f}',
            'count': len(in_range),
            'claimed': round(claimed, 3),
            'actual': round(actual, 3),
            'gap': round(actual - claimed, 3),
            # Overconfidence is the dangerous direction: it means wrong
            # receipts skip review. Underconfidence only wastes attention.
            'verdict': (
                'overconfident' if actual < claimed - 0.05
                else 'underconfident' if actual > claimed + 0.05
                else 'well calibrated'
            ),
        })
    return buckets
