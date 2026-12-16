"""Bank + receipt cash-flow summaries for Ask Zeno and savings goals."""

from datetime import date

from sqlalchemy import func

from models import db, Receipt, BankTransaction


def month_start(months_back):
    """First day of the calendar month N months ago (0 = current month)."""
    today = date.today()
    month = today.month - months_back
    year = today.year
    while month <= 0:
        month += 12
        year -= 1
    return date(year, month, 1)


def _month_group_col():
    if db.engine.dialect.name == 'postgresql':
        return func.to_char(Receipt.transaction_date, 'YYYY-MM')
    return func.strftime('%Y-%m', Receipt.transaction_date)


def summarize_cash_flow(user_id, months=3):
    """Return monthly bank flows, receipt spend, and averages for a user."""
    months = min(max(int(months or 3), 1), 12)
    start = month_start(months - 1)

    txns = BankTransaction.query.filter(
        BankTransaction.user_id == user_id,
        BankTransaction.pending == False,  # noqa: E712
        BankTransaction.date >= start,
    ).all()

    monthly_bank = {}
    for t in txns:
        key = t.date.strftime('%Y-%m')
        bucket = monthly_bank.setdefault(key, {'inflow': 0.0, 'outflow': 0.0})
        amt = float(t.amount)
        if amt > 0:
            bucket['outflow'] += amt
        else:
            bucket['inflow'] += abs(amt)

    month_col = _month_group_col()
    receipt_rows = (
        Receipt.query.filter(
            Receipt.user_id == user_id,
            Receipt.is_deleted == False,  # noqa: E712
            Receipt.transaction_date >= start,
            Receipt.amount.isnot(None),
        )
        .with_entities(month_col, func.sum(Receipt.amount))
        .group_by(month_col)
        .all()
    )
    monthly_receipts = {
        (month_key or 'unknown'): float(total or 0) for month_key, total in receipt_rows
    }

    all_months = sorted(set(monthly_bank) | set(monthly_receipts))
    per_month = []
    total_in = total_out = total_receipt_spend = 0.0
    for key in all_months:
        bank = monthly_bank.get(key, {'inflow': 0.0, 'outflow': 0.0})
        receipt_spend = monthly_receipts.get(key, 0.0)
        net = bank['inflow'] - bank['outflow']
        per_month.append({
            'month': key,
            'bank_inflow': round(bank['inflow'], 2),
            'bank_outflow': round(bank['outflow'], 2),
            'bank_net': round(net, 2),
            'receipt_spending': round(receipt_spend, 2),
        })
        total_in += bank['inflow']
        total_out += bank['outflow']
        total_receipt_spend += receipt_spend

    n = max(len(all_months), 1)
    avg_net = (total_in - total_out) / n
    avg_out = total_out / n
    return {
        'months_analyzed': months,
        'period_start': start.isoformat(),
        'has_bank_data': len(txns) > 0,
        'monthly': per_month,
        'averages': {
            'monthly_bank_inflow': round(total_in / n, 2),
            'monthly_bank_outflow': round(total_out / n, 2),
            'monthly_bank_net': round(avg_net, 2),
            'monthly_receipt_spending': round(total_receipt_spend / n, 2),
        },
        'note': (
            'Bank outflows include all card/charge activity, not just business expenses. '
            'Use receipt spending for business-specific totals when available.'
        ),
    }


def monthly_surplus_for_goals(user_id, months=3):
    """Best-effort monthly amount available toward savings goals."""
    summary = summarize_cash_flow(user_id, months=months)
    avg = summary['averages']
    if summary['has_bank_data'] and avg['monthly_bank_net'] > 0:
        return round(avg['monthly_bank_net'], 2)
    # Fallback: rough discretionary = inflow minus receipt business spend
    if summary['has_bank_data']:
        surplus = avg['monthly_bank_inflow'] - avg['monthly_receipt_spending']
        return round(max(surplus, 0), 2)
    return 0.0
