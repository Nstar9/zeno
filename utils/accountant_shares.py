"""Sharing a year of books with an accountant, by link.

The accountant channel -- one bookkeeper carrying twenty or fifty clients --
is the distribution that compounds without ad spend, and it starts with the
simplest possible thing: the customer sends their accountant a link, and the
accountant can see the year without creating an account.

That link is a key to someone's finances, so:

**Shown once, stored as a hash.** The customer copies it when it is made. The
database keeps only its SHA-256, so a leaked database backup contains no
working links.

**Always ends.** Every link expires (at most 90 days), can be turned off at any
moment, and stops working if the owner's plan lapses.

**The owner can see its use.** Each open, download and receipt view is
recorded. The visitor is a keyed hash of address and browser -- enough to say
"opened by two different people", never enough to recover an address.

**One year, read-only, nothing else.** No account details, no other years, no
way to change anything. Documents are served through links that expire in
minutes, so a copied document URL goes dead on its own.

The token travels in the URL fragment and a request header, never a path or
query string, for the same reasons as a close request (routes/close_requests).
"""

import hashlib
import secrets
from datetime import date, datetime, timedelta

from flask import current_app

DEFAULT_DAYS = 30
MAX_DAYS = 90
MAX_ACTIVE = 10
RECEIPTS_PER_PAGE = 50
DOCUMENT_LINK_SECONDS = 600

ACTION_OPENED = 'opened'
ACTION_DOWNLOADED = 'downloaded'
ACTION_RECEIPTS = 'receipts'


class ShareError(Exception):
    """A share that cannot be made. Message is safe to show the customer."""


class ShareGone(ShareError):
    """A link that no longer works. Message is safe to show whoever holds it."""


def hash_token(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def find_share(token):
    from models import AccountantShare

    if not token or len(token) > 128:
        return None
    return AccountantShare.query.filter_by(token_hash=hash_token(token)).first()


def share_link(token):
    frontend = current_app.config.get('FRONTEND_URL', 'https://zeno.example.com').rstrip('/')
    return f'{frontend}/accountant#{token}'


def status_of(share, now=None):
    now = now or datetime.utcnow()
    if share.revoked_at is not None:
        return 'revoked'
    if share.expires_at <= now:
        return 'expired'
    return 'active'


# --------------------------------------------------------------------------
# The owner's side
# --------------------------------------------------------------------------

def create_share(user, year, label, days=DEFAULT_DAYS, now=None):
    """Make a link. Returns (share, token); the token is never retrievable again."""
    from models import db, AccountantShare

    now = now or datetime.utcnow()
    try:
        year = int(year)
    except (TypeError, ValueError):
        raise ShareError('Choose a tax year.')
    if not 2000 <= year <= now.year:
        raise ShareError('Choose a tax year that has already started.')

    label = ' '.join(str(label or '').split())[:120]
    if len(label) < 2:
        raise ShareError('Say who this link is for, so you can recognise it later.')

    try:
        days = int(days)
    except (TypeError, ValueError):
        raise ShareError(f'A link lasts between 1 and {MAX_DAYS} days.')
    if not 1 <= days <= MAX_DAYS:
        raise ShareError(f'A link lasts between 1 and {MAX_DAYS} days.')

    open_links = AccountantShare.query.filter(
        AccountantShare.user_id == user.id,
        AccountantShare.revoked_at.is_(None),
        AccountantShare.expires_at > now,
    ).count()
    if open_links >= MAX_ACTIVE:
        raise ShareError(f'You already have {MAX_ACTIVE} links open. Turn one off first.')

    token = secrets.token_urlsafe(32)
    share = AccountantShare(
        user_id=user.id, year=year, label=label, token_hash=hash_token(token),
        created_at=now, expires_at=now + timedelta(days=days),
    )
    db.session.add(share)
    db.session.commit()
    return share, token


def revoke_share(share, now=None):
    from models import db

    if share.revoked_at is None:
        share.revoked_at = now or datetime.utcnow()
        db.session.commit()
    return share


def owner_view(share, now=None):
    views = share.views.all()
    return {
        'id': str(share.id),
        'year': share.year,
        'label': share.label,
        'status': status_of(share, now),
        'created_at': share.created_at.isoformat() + 'Z',
        'expires_at': share.expires_at.isoformat() + 'Z',
        'revoked_at': share.revoked_at.isoformat() + 'Z' if share.revoked_at else None,
        'last_viewed_at': share.last_viewed_at.isoformat() + 'Z' if share.last_viewed_at else None,
        'opened': sum(1 for v in views if v.action == ACTION_OPENED),
        'downloads': sum(1 for v in views if v.action == ACTION_DOWNLOADED),
        'visitors': len({v.visitor for v in views}),
    }


# --------------------------------------------------------------------------
# The accountant's side
# --------------------------------------------------------------------------

def ensure_available(share, now=None):
    """The owner behind a working link, or ShareGone saying why it does not work."""
    from models import db, User
    from utils.plan_limits import TAX, has_tier

    status = status_of(share, now)
    if status == 'revoked':
        raise ShareGone('The person who shared these books has turned this link off.')
    if status == 'expired':
        raise ShareGone('This link has expired. Ask for a new one.')
    owner = db.session.get(User, share.user_id)
    if owner is None or not has_tier(owner, TAX):
        raise ShareGone('This link is no longer available.')
    return owner


def record_use(share, action, ip_address, user_agent, now=None):
    from models import db, AccountantShareView

    now = now or datetime.utcnow()
    secret = current_app.config.get('SECRET_KEY') or ''
    visitor = hashlib.sha256(f'{secret}|{ip_address or ""}|{user_agent or ""}'.encode('utf-8')).hexdigest()[:16]
    db.session.add(AccountantShareView(
        share_id=share.id, action=action, visitor=visitor,
        user_agent=(user_agent or '')[:160] or None, at=now,
    ))
    share.last_viewed_at = now
    db.session.commit()


def shared_books(share, owner):
    """The year as the accountant sees it. No email, no ids, no storage keys."""
    from models import ClosePeriod
    from utils.accountant_package import year_in_books

    books = year_in_books(owner, share.year)
    rules = books['rules']
    closed = ClosePeriod.query.filter(
        ClosePeriod.user_id == owner.id,
        ClosePeriod.status == ClosePeriod.STATUS_CLOSED,
        ClosePeriod.period_start >= date(share.year, 1, 1),
        ClosePeriod.period_start <= date(share.year, 12, 31),
    ).order_by(ClosePeriod.period_start).all()

    expenses = books['expenses']
    return {
        'prepared_for': owner.full_name or 'The account holder',
        'label': share.label,
        'year': share.year,
        'expires_at': share.expires_at.isoformat() + 'Z',
        'form': rules['form'],
        'line_label': rules['line_label'],
        'disclaimer': rules['disclaimer'],
        'summary': {
            'business_income': books['business_income'],
            'total_expenses': books['total_expenses'],
            'potential_deductions': books['potential_deductions'],
            'net_profit': books['net_profit'],
            'receipts': len(expenses),
            'with_document': sum(1 for e in expenses if e['has_document']),
            'confirmed': sum(1 for e in expenses if e['confirmed']),
        },
        'lines': books['lines'],
        'income': books['income'],
        'excluded': books['excluded'],
        'needs_attention': books['needs_attention'],
        # Months a reviewer signed off, with the numbers as they stood then.
        'closed_months': [
            {
                'month': p.period_start.strftime('%B'),
                'closed_at': p.closed_at.isoformat() + 'Z' if p.closed_at else None,
                'income': (p.snapshot or {}).get('income'),
                'expenses': (p.snapshot or {}).get('expenses'),
            }
            for p in closed
        ],
    }


def shared_receipts(share, owner, page=1):
    """One page of the year's receipts, each document behind a link that expires in minutes."""
    from utils.accountant_package import year_in_books
    from utils.storage import sign_image_url

    try:
        page = max(int(page), 1)
    except (TypeError, ValueError):
        page = 1
    expenses = year_in_books(owner, share.year)['expenses']
    start = (page - 1) * RECEIPTS_PER_PAGE

    rows = []
    for entry in expenses[start:start + RECEIPTS_PER_PAGE]:
        row = {key: entry[key] for key in
               ('date', 'vendor', 'amount', 'currency', 'category', 'line', 'deductible', 'confirmed')}
        row['document_url'] = (
            sign_image_url(entry['document'], expires_in=DOCUMENT_LINK_SECONDS) if entry['document'] else None
        )
        rows.append(row)

    return {'page': page, 'per_page': RECEIPTS_PER_PAGE, 'total': len(expenses), 'receipts': rows}
