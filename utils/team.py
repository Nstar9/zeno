"""People who work in a business's books besides its owner.

A Zeno account is a business. Until now one person -- the owner -- could
act in it. A small business has someone who uploads the receipts, and an
accountant who needs to see everything and change nothing. Both act *in*
the owner's books, as themselves, under a role:

  * **staff** put evidence in and answer Zeno's questions: receipts,
    invoices and customers, the month's request. They do not see the bank,
    the tax estimate, billing or settings.
  * **accountant** reads everything financial and can export it, and can
    record TDS credits (that is their job). Nothing else changes by their
    hand.
  * The **owner** is the account itself; nothing here limits them.

How it works: the signed-in person stays who they are (the JWT identity,
and the ledger's actor), and says which books they are acting in with the
`X-Business` header. A hook on every request checks that they are an
active member of that business and that their role permits the endpoint;
`current_business_id()` then gives routes the business whose data to read
and write. A person who sends no header acts in their own books.

Invites go to an email address and can only be accepted by an account
signed in with that address -- a forwarded link is worth nothing to anyone
else. The token is hashed at rest and expires.
"""

import hashlib
import re
import secrets
from datetime import datetime, timedelta

from flask import current_app, g, jsonify, request

HEADER = 'X-Business'
JOIN_HEADER = 'X-Join-Token'

ROLE_OWNER = 'owner'
ROLE_STAFF = 'staff'
ROLE_ACCOUNTANT = 'accountant'
INVITABLE_ROLES = (ROLE_STAFF, ROLE_ACCOUNTANT)

INVITE_LIFETIME = timedelta(days=14)
MAX_MEMBERS = 25

READ = ('GET', 'HEAD', 'OPTIONS')

#: What staff may do, by blueprint. A blueprint here with None means every
#: endpoint in it; a set means only those endpoints (plus any GET when the
#: set includes '*read').
STAFF = {
    'receipts': None,
    'invoices': None,
    'duplicates': None,
    'notifications': None,
    'email_receipts': None,
    'close': {'*read', 'close.create_period', 'close.refresh_period', 'close.submit_period',
              'close.answer_request_item', 'close.request_item_evidence'},
    'stats': {'stats.get_summary', 'stats.get_monthly_stats', 'stats.get_category_stats',
              'stats.get_deductions', 'stats.get_onboarding'},
    'bank': {'*read', 'bank.match_transaction', 'bank.dismiss_transaction'},
    'account': {'account.get_plan', 'account.get_business_profile'},
    'team': {'team.list_memberships', 'team.leave'},
}

#: What an accountant may write; everything financial is readable.
ACCOUNTANT_WRITES = {'account.add_tds', 'account.import_tds', 'account.delete_tds',
                     'exports.export_excel', 'exports.export_csv', 'exports.export_pdf',
                     'exports.export_accountant_package', 'close.refresh_period', 'team.leave'}
ACCOUNTANT_HIDDEN = {'billing', 'admin', 'tasks', 'accountant_shares', 'chat', 'referrals'}
ACCOUNTANT_HIDDEN_ENDPOINTS = {'account.export_account_data', 'account.delete_account', 'account.get_whatsapp'}

#: Blueprints that never act in another business's books: who you are is
#: not a question of whose books you are looking at.
IDENTITY_ONLY = {'auth', 'early_access', 'tasks', 'admin', 'shared_invoice', 'close_requests'}


class TeamError(Exception):
    """Something the customer can act on. The message is written for them."""

    code = 'TEAM'
    status = 400


class NotAMember(TeamError):
    code = 'NOT_A_MEMBER'
    status = 403


class RoleForbidden(TeamError):
    code = 'ROLE_FORBIDDEN'
    status = 403


# --------------------------------------------------------------------------
# Permissions
# --------------------------------------------------------------------------

def permits(role, endpoint, method):
    """Whether a role may call an endpoint ('blueprint.function') with a method."""
    if role == ROLE_OWNER:
        return True
    blueprint = (endpoint or '').split('.', 1)[0]
    if blueprint in IDENTITY_ONLY:
        return True
    if role == ROLE_ACCOUNTANT:
        if blueprint in ACCOUNTANT_HIDDEN or endpoint in ACCOUNTANT_HIDDEN_ENDPOINTS:
            return False
        return method in READ or endpoint in ACCOUNTANT_WRITES
    if role == ROLE_STAFF:
        allowed = STAFF.get(blueprint, ())
        if allowed is None:
            return True
        if '*read' in allowed and method in READ:
            return True
        return endpoint in allowed
    return False


# --------------------------------------------------------------------------
# Resolving whose books a request acts in
# --------------------------------------------------------------------------

def current_business_id():
    """The business whose data this request reads and writes, as a UUID string.

    The acting business when an X-Business header was accepted; otherwise
    the signed-in person's own account.
    """
    from flask_jwt_extended import get_jwt_identity

    acting = getattr(g, 'business_id', None)
    return str(acting) if acting else get_jwt_identity()


def current_role():
    return getattr(g, 'business_role', None) or ROLE_OWNER


def membership_for(business_id, member_id):
    from models import BusinessMember

    return BusinessMember.query.filter_by(
        business_id=business_id, member_id=member_id, status=BusinessMember.STATUS_ACTIVE,
    ).first()


def _resolve(identity):
    import uuid

    raw = (request.headers.get(HEADER) or '').strip()
    if not raw:
        return None
    try:
        business_id = uuid.UUID(raw)
    except ValueError:
        raise NotAMember('That business does not exist.')
    if str(business_id) == str(identity):
        return None
    membership = membership_for(business_id, uuid.UUID(str(identity)))
    if membership is None:
        raise NotAMember('You are not a member of that business, or your access was removed.')
    return membership


def install(app):
    """Check the acting business on every request that names one."""

    @app.before_request
    def _act_as():
        # Never inherit an acting business from an earlier request. Flask
        # gives each request its own `g`, but a test that holds one app
        # context open shares it -- and a stale business here would read
        # someone else's books.
        for key in ('business_id', 'business_role', 'membership'):
            g.pop(key, None)
        if request.method == 'OPTIONS' or request.path.startswith('/internal/'):
            return None
        if not (request.headers.get(HEADER) or '').strip():
            return None
        try:
            from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

            verify_jwt_in_request(optional=True)
            identity = get_jwt_identity()
        except Exception:
            identity = None
        if not identity:
            return None      # the route's own auth will answer 401
        try:
            membership = _resolve(identity)
            if membership is None:
                return None
            if not permits(membership.role, request.endpoint, request.method):
                raise RoleForbidden(
                    'Your role in this business does not allow that. '
                    f'You are {"an" if membership.role == ROLE_ACCOUNTANT else "a"} {membership.role}.'
                )
        except TeamError as exc:
            return jsonify({'error': 'Not allowed', 'message': str(exc), 'code': exc.code}), exc.status

        g.business_id = membership.business_id
        g.business_role = membership.role
        g.membership = membership
        # The ledger keeps attributing changes to the person; it also says
        # whose books they were in, so "who changed this" has a full answer.
        from utils.ledger import _actor

        current = _actor.get()
        if current:
            g._team_ledger_token = _actor.set({
                **current,
                'detail': {**(current.get('detail') or {}), 'business_id': str(membership.business_id),
                           'role': membership.role},
            })
        return None

    @app.teardown_request
    def _clear(_exc):
        token = g.pop('_team_ledger_token', None)
        if token is not None:
            from utils.ledger import _actor

            try:
                _actor.reset(token)
            except ValueError:
                pass


# --------------------------------------------------------------------------
# Invites
# --------------------------------------------------------------------------

def hash_token(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def join_link(token):
    frontend = current_app.config.get('FRONTEND_URL', 'https://zeno.example.com').rstrip('/')
    return f'{frontend}/join#{token}'


def _clean_email(raw):
    email = str(raw or '').strip().lower()
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
        raise TeamError('Enter the email address to invite.')
    return email


def business_name(owner):
    from models import BusinessProfile

    profile = BusinessProfile.query.filter_by(user_id=owner.id).first()
    return getattr(profile, 'business_name', None) or owner.full_name or owner.email


def invite(owner, email, role, now=None):
    """Invite an address into the owner's books. Returns (membership, link)."""
    from models import db, BusinessMember, User

    now = now or datetime.utcnow()
    email = _clean_email(email)
    if role not in INVITABLE_ROLES:
        raise TeamError('Choose staff or accountant.')
    if email == (owner.email or '').lower():
        raise TeamError('That is your own address. You already own these books.')
    rows = BusinessMember.query.filter_by(business_id=owner.id).all()
    live = [m for m in rows if m.status != BusinessMember.STATUS_REVOKED]
    if len(live) >= MAX_MEMBERS:
        raise TeamError(f'A business can have up to {MAX_MEMBERS} people. Remove someone first.')
    existing = next((m for m in live if m.email == email), None)
    if existing is not None and existing.status == BusinessMember.STATUS_ACTIVE:
        raise TeamError(f'{email} is already {existing.role} in this business.')

    token = secrets.token_urlsafe(32)
    if existing is not None:
        # A fresh link for a pending invite; the old one stops working.
        membership = existing
        membership.role = role
    else:
        membership = BusinessMember(business_id=owner.id, email=email, role=role, invited_by=owner.id)
        db.session.add(membership)
    membership.role = role
    membership.status = BusinessMember.STATUS_INVITED
    membership.token_hash = hash_token(token)
    membership.invited_at = now
    membership.expires_at = now + INVITE_LIFETIME
    membership.member_id = None
    db.session.commit()

    link = join_link(token)
    _send_invite(owner, membership, link)
    return membership, link


def _send_invite(owner, membership, link):
    """Best effort: the owner always gets the link to send themselves."""
    from utils.messaging import ChannelError, EmailChannel, Message

    channel = EmailChannel()
    if not channel.configured():
        return False
    name = business_name(owner)
    role = 'their accountant' if membership.role == ROLE_ACCOUNTANT else 'staff'
    subject = f'{owner.full_name or owner.email} invited you to {name} on Zeno'
    text = (f'{owner.full_name or owner.email} has invited you to work in the books of {name} as {role}.\n\n'
            f'Accept here (sign in with {membership.email}):\n{link}\n\nThe link works for 14 days.')
    html = (f'<p>{owner.full_name or owner.email} has invited you to work in the books of <b>{name}</b> as {role}.</p>'
            f'<p><a href="{link}">Accept the invite</a> — sign in with {membership.email}.</p>'
            f'<p style="color:#666">The link works for 14 days.</p>')

    class _To:
        email = membership.email
        id = membership.id

    try:
        channel.send(_To(), Message(subject=subject, html=html, text=text))
        return True
    except ChannelError:
        return False


def find_invite(token):
    from models import BusinessMember

    if not token or len(token) > 128:
        return None
    return BusinessMember.query.filter_by(token_hash=hash_token(token)).first()


def invite_view(membership, now=None):
    """What the invited person sees before accepting. Nothing about the books."""
    from models import BusinessMember

    now = now or datetime.utcnow()
    if membership.status == BusinessMember.STATUS_REVOKED:
        raise TeamError('This invite was withdrawn.')
    if membership.status == BusinessMember.STATUS_ACTIVE:
        raise TeamError('This invite has already been accepted.')
    if membership.expires_at <= now:
        raise TeamError('This invite has expired. Ask for a new one.')
    owner = membership.business
    return {
        'business': business_name(owner),
        'invited_by': owner.full_name or owner.email,
        'role': membership.role,
        'email': membership.email,
    }


def accept(token, user, now=None):
    """The invited address, signed in, takes up the invite."""
    from models import db, BusinessMember

    now = now or datetime.utcnow()
    membership = find_invite(token)
    if membership is None:
        raise TeamError('This invite link does not work. Ask for a new one.')
    invite_view(membership, now)      # raises for withdrawn, used, expired
    if user.id == membership.business_id:
        raise TeamError('You own these books already.')
    if (user.email or '').lower() != membership.email:
        raise TeamError(f'This invite was sent to {membership.email}. Sign in with that address to accept it.')
    membership.member_id = user.id
    membership.status = BusinessMember.STATUS_ACTIVE
    membership.accepted_at = now
    membership.token_hash = None
    db.session.commit()
    return membership


def revoke(owner, membership_id, now=None):
    import uuid

    from models import db, BusinessMember

    now = now or datetime.utcnow()
    try:
        membership = db.session.get(BusinessMember, uuid.UUID(str(membership_id)))
    except (ValueError, TypeError):
        membership = None
    if membership is None or membership.business_id != owner.id:
        raise TeamError('That person is not in this business.')
    membership.status = BusinessMember.STATUS_REVOKED
    membership.revoked_at = now
    membership.token_hash = None
    db.session.commit()
    return membership


def leave(user, business_id, now=None):
    import uuid

    from models import db, BusinessMember

    now = now or datetime.utcnow()
    try:
        membership = membership_for(uuid.UUID(str(business_id)), user.id)
    except (ValueError, TypeError):
        membership = None
    if membership is None:
        raise TeamError('You are not a member of that business.')
    membership.status = BusinessMember.STATUS_REVOKED
    membership.revoked_at = now
    db.session.commit()
    return membership


def team_for(owner):
    from models import BusinessMember

    rows = BusinessMember.query.filter_by(business_id=owner.id).order_by(BusinessMember.invited_at.asc()).all()
    return [m.to_dict() for m in rows if m.status != BusinessMember.STATUS_REVOKED]


def memberships_for(user):
    """The businesses a person can act in, besides their own."""
    from models import BusinessMember

    rows = BusinessMember.query.filter_by(member_id=user.id, status=BusinessMember.STATUS_ACTIVE).all()
    return [{
        'business_id': str(m.business_id),
        'business': business_name(m.business),
        'role': m.role,
        'since': m.accepted_at.isoformat() + 'Z' if m.accepted_at else None,
    } for m in rows]
