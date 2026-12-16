"""Match bank transactions to receipts — the engine behind "catch".

For every unmatched bank charge, find the user's receipt that most likely
documents it. Charges with no plausible receipt are the product's headline
output: spending the user forgot to log.

Scoring (0.0 - 1.0):
    amount   50%  — exact (within $0.01) scores full; within 2% scores half
                    (tips/FX can shift card amounts slightly)
    date     25%  — same day full; linear falloff to zero at ±5 days
    vendor   25%  — exact / containment / word-overlap, same approach as
                    utils/duplicate_detector.py

A score >= AUTO_MATCH_THRESHOLD links the pair automatically.
"""
from datetime import timedelta
from decimal import Decimal

from models import db, BankTransaction, Receipt

AUTO_MATCH_THRESHOLD = 0.80
DATE_WINDOW_DAYS = 5
AMOUNT_TOLERANCE_PCT = Decimal('0.02')


def _vendor_similarity(vendor, *candidates):
    """Best similarity between a receipt vendor and any bank-side name."""
    vendor = (vendor or '').lower().strip()
    if not vendor:
        return 0.0
    best = 0.0
    for cand in candidates:
        cand = (cand or '').lower().strip()
        if not cand:
            continue
        if vendor == cand:
            return 1.0
        if vendor in cand or cand in vendor:
            best = max(best, 0.75)
            continue
        words1, words2 = set(vendor.split()), set(cand.split())
        if words1 and words2:
            common = words1 & words2
            if common:
                best = max(best, 0.6 * len(common) / min(len(words1), len(words2)))
    return best


def score_pair(transaction, receipt):
    """Confidence (0-1) that `receipt` documents `transaction`."""
    if receipt.amount is None or transaction.amount is None:
        return 0.0

    t_amount = Decimal(transaction.amount)
    r_amount = Decimal(receipt.amount)

    # Amount (50%)
    diff = abs(t_amount - r_amount)
    if diff <= Decimal('0.01'):
        amount_score = 0.5
    elif t_amount > 0 and diff / t_amount <= AMOUNT_TOLERANCE_PCT:
        amount_score = 0.25
    else:
        return 0.0  # amounts that disagree beyond tolerance are not a match

    # Date (25%)
    date_score = 0.0
    if receipt.transaction_date and transaction.date:
        days = abs((receipt.transaction_date - transaction.date).days)
        if days <= DATE_WINDOW_DAYS:
            date_score = 0.25 * (1 - days / (DATE_WINDOW_DAYS + 1))

    # Vendor (25%)
    vendor_score = 0.25 * _vendor_similarity(
        receipt.vendor_name, transaction.merchant_name, transaction.name
    )

    return round(amount_score + date_score + vendor_score, 4)


def find_best_receipt(transaction, user_id):
    """Best (receipt, score) candidate for a transaction, or (None, 0)."""
    window_start = transaction.date - timedelta(days=DATE_WINDOW_DAYS)
    window_end = transaction.date + timedelta(days=DATE_WINDOW_DAYS)

    already_matched = db.session.query(BankTransaction.matched_receipt_id).filter(
        BankTransaction.user_id == user_id,
        BankTransaction.matched_receipt_id.isnot(None),
        BankTransaction.id != transaction.id,
    )

    candidates = Receipt.query.filter(
        Receipt.user_id == user_id,
        Receipt.is_deleted == False,
        Receipt.amount.isnot(None),
        Receipt.transaction_date >= window_start,
        Receipt.transaction_date <= window_end,
        ~Receipt.id.in_(already_matched),
    ).all()

    best_receipt, best_score = None, 0.0
    for receipt in candidates:
        score = score_pair(transaction, receipt)
        if score > best_score:
            best_receipt, best_score = receipt, score
    return best_receipt, best_score


def match_user_transactions(user_id):
    """Run matching over every unmatched transaction for a user.

    Returns {'matched': n, 'unmatched': n} and commits the session.
    """
    pending = BankTransaction.query.filter_by(
        user_id=user_id, match_status='unmatched'
    ).order_by(BankTransaction.date.desc()).all()

    matched = 0
    # A closed month's matches were reviewed and signed off. Re-matching them
    # would rewrite reviewed books -- and would trip the period lock on the
    # first one, failing every open month in the same run.
    from utils.close import closed_ranges, in_closed_range

    locked = closed_ranges(user_id)

    for txn in pending:
        if in_closed_range(locked, txn.date):
            continue
        receipt, score = find_best_receipt(txn, user_id)
        if receipt and score >= AUTO_MATCH_THRESHOLD:
            txn.matched_receipt_id = receipt.id
            txn.match_status = 'matched'
            txn.match_confidence = score
            matched += 1
    db.session.commit()
    return {'matched': matched, 'unmatched': len(pending) - matched}
