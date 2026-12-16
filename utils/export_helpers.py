"""Shared helpers for receipt exports (Excel, CSV, PDF)."""

import uuid
from collections import defaultdict
from datetime import datetime

from models import Receipt, User, db
from utils.tax import rule_for_category

# Signed receipt links in exports stay valid long enough for an accountant download.
EXPORT_RECEIPT_URL_TTL = 7 * 24 * 3600

EXPORT_HEADERS = [
    'Date',
    'Vendor',
    'Amount',
    'Currency',
    'Category',
    'Schedule C Line',
    'Schedule C Category',
    'Deductible Amount',
    'Deductible %',
    'AI Confidence',
    'Verified',
    'Notes',
    'Receipt Link',
    'Expense ID',
]

ZENO_TEAL = '0E8C80'
ZENO_TEAL_DARK = '0A6B62'


def parse_user_id(raw_id):
    try:
        return uuid.UUID(str(raw_id))
    except (ValueError, TypeError):
        return None


def fetch_user(raw_id):
    uid = parse_user_id(raw_id)
    if not uid:
        return None
    return db.session.get(User, uid)


def fetch_receipts(user_id, data=None):
    """Query receipts with optional date/category filters."""
    data = data or {}
    uid = parse_user_id(user_id)
    if not uid:
        return []

    query = Receipt.query.filter_by(user_id=uid, is_deleted=False)

    date_from = data.get('date_from')
    if date_from:
        try:
            query = query.filter(
                Receipt.transaction_date >= datetime.strptime(date_from, '%Y-%m-%d').date()
            )
        except ValueError:
            pass

    date_to = data.get('date_to')
    if date_to:
        try:
            query = query.filter(
                Receipt.transaction_date <= datetime.strptime(date_to, '%Y-%m-%d').date()
            )
        except ValueError:
            pass

    category = data.get('category')
    if category and category != 'All':
        query = query.filter_by(category=category)

    return query.order_by(Receipt.transaction_date.desc().nullslast(), Receipt.created_at.desc()).all()


def signed_receipt_url(image_url):
    if not image_url:
        return ''
    try:
        from utils.storage import sign_image_url
        return sign_image_url(image_url, expires_in=EXPORT_RECEIPT_URL_TTL)
    except Exception:
        return image_url or ''


def receipt_to_row(receipt, jurisdiction=None):
    from utils.tax import jurisdiction_for

    category = receipt.category or 'Other'
    rule = rule_for_category(category, jurisdiction or jurisdiction_for(receipt.user_id))
    amount = float(receipt.amount) if receipt.amount else 0.0
    deductible_amt = round(amount * rule['deductible'], 2)
    conf = float(receipt.extraction_confidence) if receipt.extraction_confidence is not None else None

    return {
        'date': receipt.transaction_date.strftime('%Y-%m-%d') if receipt.transaction_date else '',
        'vendor': receipt.vendor_name or '',
        'amount': amount,
        'currency': receipt.currency or 'USD',
        'category': category,
        'schedule_c_line': rule['line'],
        'schedule_c_label': rule['label'],
        'deductible_amount': deductible_amt,
        'deductible_pct': int(rule['deductible'] * 100),
        'confidence': f'{int(conf * 100)}%' if conf is not None else '',
        'verified': 'Yes' if receipt.is_verified else 'No',
        'notes': (receipt.notes or '').replace('\n', ' ').strip(),
        'receipt_url': signed_receipt_url(receipt.image_url),
        'expense_id': str(receipt.id),
    }


def rows_from_receipts(receipts, jurisdiction=None):
    from utils.tax import jurisdiction_for

    receipts = list(receipts)
    if receipts and jurisdiction is None:
        jurisdiction = jurisdiction_for(receipts[0].user_id)
    return [receipt_to_row(r, jurisdiction) for r in receipts]


def summarize_rows(rows, jurisdiction=None):
    total_spent = sum(r['amount'] for r in rows)
    total_deductible = sum(r['deductible_amount'] for r in rows)

    by_category = defaultdict(lambda: {'spent': 0.0, 'deductible': 0.0, 'count': 0})
    for row in rows:
        cat = row['category']
        by_category[cat]['spent'] += row['amount']
        by_category[cat]['deductible'] += row['deductible_amount']
        by_category[cat]['count'] += 1

    category_summary = []
    for cat, stats in sorted(by_category.items(), key=lambda x: x[1]['spent'], reverse=True):
        rule = rule_for_category(cat, jurisdiction or 'US')
        category_summary.append({
            'category': cat,
            'schedule_c_line': rule['line'],
            'schedule_c_label': rule['label'],
            'count': stats['count'],
            'spent': round(stats['spent'], 2),
            'deductible': round(stats['deductible'], 2),
        })

    by_line = defaultdict(lambda: {'spent': 0.0, 'deductible': 0.0, 'count': 0, 'label': ''})
    for row in rows:
        line = row['schedule_c_line']
        by_line[line]['spent'] += row['amount']
        by_line[line]['deductible'] += row['deductible_amount']
        by_line[line]['count'] += 1
        by_line[line]['label'] = row['schedule_c_label']

    schedule_c_summary = sorted(
        [
            {
                'line': line,
                'label': stats['label'],
                'count': stats['count'],
                'spent': round(stats['spent'], 2),
                'deductible': round(stats['deductible'], 2),
            }
            for line, stats in by_line.items()
        ],
        key=lambda x: x['line'],
    )

    return {
        'receipt_count': len(rows),
        'total_spent': round(total_spent, 2),
        'total_deductible': round(total_deductible, 2),
        'category_summary': category_summary,
        'schedule_c_summary': schedule_c_summary,
    }


def filename_suffix(data, ext):
    date_from = data.get('date_from')
    date_to = data.get('date_to')
    date_range = ''
    if date_from and date_to:
        date_range = f'_{date_from}_to_{date_to}'
    elif date_from:
        date_range = f'_from_{date_from}'
    elif date_to:
        date_range = f'_to_{date_to}'
    return f'zeno-expenses{date_range}_{datetime.now().strftime("%Y%m%d")}.{ext}'


def row_values(row):
    return [
        row['date'],
        row['vendor'],
        row['amount'],
        row['currency'],
        row['category'],
        row['schedule_c_line'],
        row['schedule_c_label'],
        row['deductible_amount'],
        row['deductible_pct'],
        row['confidence'],
        row['verified'],
        row['notes'],
        row['receipt_url'],
        row['expense_id'],
    ]
