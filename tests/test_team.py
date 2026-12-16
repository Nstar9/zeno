"""Staff and accountants acting in a business's books.

The person stays who they are; the books they act in come from a header
their role has to permit. These tests hold the rules: an invite is only
good for the address it went to, a staff member can put evidence in but
cannot see the bank or the tax estimate, an accountant reads everything
and changes nothing (except the TDS credits that are their job), a removed
member is locked out on the next request, and the ledger records the
person and whose books they were in.
"""

import io
from datetime import datetime, timedelta

import pytest
from flask_jwt_extended import create_access_token

from models import db, BusinessMember, LedgerEvent, Receipt, User
from utils.eligibility import save_profile
from utils.tasks import CollectingBackend, reset_queue
from utils.team import HEADER, TeamError, accept, invite, memberships_for, permits, revoke

OWNER = 'owner@shop.example'
STAFF = 'ravi@shop.example'
CA = 'ca@firm.example'


@pytest.fixture
def collecting(app):
    with app.app_context():
        reset_queue()
        app._zeno_queue = CollectingBackend()
        yield app._zeno_queue
        reset_queue()


def _user(app, email, name):
    with app.app_context():
        user = User(email=email, full_name=name)
        user.set_password('TestPassword123')
        db.session.add(user)
        db.session.commit()
        return user.id


def _headers(app, user_id, business_id=None):
    with app.app_context():
        headers = {'Authorization': f'Bearer {create_access_token(identity=str(user_id))}'}
    if business_id:
        headers[HEADER] = str(business_id)
    return headers


@pytest.fixture
def shop(app):
    """An owner with a named business, a staff member and an accountant, both accepted."""
    owner = _user(app, OWNER, 'Meera Owner')
    staff = _user(app, STAFF, 'Ravi Staff')
    ca = _user(app, CA, 'Sunita CA')
    with app.app_context():
        o = db.session.get(User, owner)
        o.subscription_status = 'active'
        o.plan_tier = 'books'
        save_profile(o, {'entity_type': 'sole_proprietor', 'country': 'IN', 'primary_currency': 'INR',
                         'has_employees': False, 'holds_inventory': False, 'multiple_currencies': False,
                         'nature': 'business', 'business_name': 'Meera Traders'})
        _, staff_link = invite(o, STAFF, 'staff')
        _, ca_link = invite(o, CA, 'accountant')
        accept(staff_link.split('#', 1)[1], db.session.get(User, staff))
        accept(ca_link.split('#', 1)[1], db.session.get(User, ca))
    return {'owner': owner, 'staff': staff, 'ca': ca}


# --- invites -----------------------------------------------------------------

def test_an_invite_is_only_good_for_the_address_it_went_to(app):
    owner = _user(app, OWNER, 'Meera')
    stranger = _user(app, 'someone@else.example', 'Stranger')
    invited = _user(app, STAFF, 'Ravi')
    with app.app_context():
        o = db.session.get(User, owner)
        membership, link = invite(o, 'Ravi@Shop.example ', 'staff')
        token = link.split('#', 1)[1]
        assert membership.status == 'invited' and membership.email == STAFF
        assert membership.token_hash is not None and token not in membership.token_hash

        with pytest.raises(TeamError, match='Sign in with that address'):
            accept(token, db.session.get(User, stranger))
        with pytest.raises(TeamError, match='own these books'):
            accept(token, o)
        accept(token, db.session.get(User, invited))
        row = db.session.get(BusinessMember, membership.id)
        assert row.status == 'active' and row.member_id == invited and row.token_hash is None
        # Used once.
        with pytest.raises(TeamError):
            accept(token, db.session.get(User, invited))
        assert [m['business'] for m in memberships_for(db.session.get(User, invited))] == ['Meera']


def test_invites_expire_and_re_inviting_replaces_the_link(app):
    owner = _user(app, OWNER, 'Meera')
    invited = _user(app, STAFF, 'Ravi')
    with app.app_context():
        o = db.session.get(User, owner)
        _, first = invite(o, STAFF, 'staff')
        _, second = invite(o, STAFF, 'accountant')
        with pytest.raises(TeamError, match='does not work'):
            accept(first.split('#', 1)[1], db.session.get(User, invited))
        later = datetime.utcnow() + timedelta(days=15)
        with pytest.raises(TeamError, match='expired'):
            accept(second.split('#', 1)[1], db.session.get(User, invited), now=later)
        with pytest.raises(TeamError, match='own address'):
            invite(o, OWNER, 'staff')
        with pytest.raises(TeamError, match='staff or accountant'):
            invite(o, 'x@y.example', 'owner')


# --- permissions -------------------------------------------------------------

def test_the_role_table_says_who_may_do_what():
    assert permits('owner', 'billing.checkout', 'POST')
    assert permits('staff', 'receipts.upload_receipt', 'POST')
    assert permits('staff', 'invoices.add_invoice', 'POST')
    assert permits('staff', 'close.answer_request_item', 'POST')
    assert permits('staff', 'close.get_period', 'GET')
    assert not permits('staff', 'close.sign_off_period', 'POST')
    assert not permits('staff', 'stats.get_tax_estimate', 'GET')
    assert not permits('staff', 'bank.create_link_token', 'POST')
    assert not permits('staff', 'billing.checkout', 'POST')
    assert not permits('staff', 'account.delete_account', 'DELETE')
    assert permits('accountant', 'stats.get_tax_estimate', 'GET')
    assert permits('accountant', 'bank.list_transactions', 'GET')
    assert permits('accountant', 'exports.export_accountant_package', 'POST')
    assert permits('accountant', 'account.import_tds', 'POST')
    assert not permits('accountant', 'receipts.upload_receipt', 'POST')
    assert not permits('accountant', 'account.export_account_data', 'GET')
    assert not permits('accountant', 'billing.status', 'GET')
    assert not permits('accountant', 'accountant_shares.list_shares', 'GET')
    # Who you are is not a question of whose books you are looking at.
    assert permits('staff', 'auth.get_current_user', 'GET')


def test_staff_put_evidence_into_the_business_not_their_own_account(app, client, shop, collecting):
    headers = _headers(app, shop['staff'], shop['owner'])
    res = client.post('/api/receipts/upload',
                      data={'file': (io.BytesIO(b'jpeg-bytes'), 'receipt.jpg', 'image/jpeg')},
                      content_type='multipart/form-data', headers=headers)
    assert res.status_code in (200, 201), res.get_json()
    with app.app_context():
        receipt = Receipt.query.one()
        assert receipt.user_id == shop['owner']
        # The ledger names the person, and whose books they were in.
        event = LedgerEvent.query.filter_by(subject_type='receipt', subject_id=receipt.id).first()
        assert event.actor_kind == 'customer' and event.actor_id == str(shop['staff'])
        assert event.detail.get('business_id') == str(shop['owner']) and event.detail.get('role') == 'staff'

    # Their own books stay empty and theirs.
    res = client.get('/api/receipts/', headers=_headers(app, shop['staff']))
    assert res.status_code == 200 and res.get_json()['receipts'] == []
    res = client.get('/api/receipts/', headers=headers)
    assert len(res.get_json()['receipts']) == 1


def test_staff_do_not_see_the_bank_the_tax_estimate_or_billing(app, client, shop):
    headers = _headers(app, shop['staff'], shop['owner'])
    for path, method in (('/api/stats/tax-estimate', 'GET'), ('/api/bank/link-token', 'POST'),
                         ('/api/billing/status', 'GET'), ('/api/account/export', 'GET'),
                         ('/api/team', 'GET'), ('/api/accountant-shares', 'GET')):
        res = client.open(path, method=method, headers=headers)
        assert res.status_code == 403, (path, res.status_code)
        assert res.get_json()['code'] == 'ROLE_FORBIDDEN', path
    assert client.get('/api/stats/summary', headers=headers).status_code == 200
    assert client.get('/api/account/plan', headers=headers).status_code == 200
    assert client.get('/api/bank/transactions', headers=headers).status_code == 200


def test_an_accountant_reads_everything_and_changes_nothing_but_tds(app, client, shop):
    headers = _headers(app, shop['ca'], shop['owner'])
    assert client.get('/api/stats/tax-estimate', headers=headers).status_code == 200
    assert client.get('/api/bank/transactions', headers=headers).status_code == 200
    assert client.get('/api/close/periods', headers=headers).status_code == 200
    res = client.post('/api/receipts/upload',
                      data={'file': (io.BytesIO(b'jpeg-bytes'), 'receipt.jpg', 'image/jpeg')},
                      content_type='multipart/form-data', headers=headers)
    assert res.status_code == 403 and res.get_json()['code'] == 'ROLE_FORBIDDEN'
    assert client.post('/api/invoices', json={}, headers=headers).status_code == 403
    assert client.get('/api/billing/status', headers=headers).status_code == 403
    res = client.post('/api/account/tds', json={'year': 2026, 'deductor_name': 'Acme', 'tds_deducted': 5000},
                      headers=headers)
    assert res.status_code in (200, 201), res.get_json()
    # Recorded in the owner's books, by the accountant.
    assert client.get('/api/account/tds?year=2026', headers=_headers(app, shop['owner'])).get_json()['total'] == 5000


def test_a_non_member_and_a_removed_member_are_locked_out(app, client, shop):
    outsider = _user(app, 'nobody@else.example', 'Nobody')
    res = client.get('/api/receipts/', headers=_headers(app, outsider, shop['owner']))
    assert res.status_code == 403 and res.get_json()['code'] == 'NOT_A_MEMBER'

    owner_headers = _headers(app, shop['owner'])
    members = client.get('/api/team', headers=owner_headers).get_json()['members']
    staff_row = next(m for m in members if m['email'] == STAFF)
    assert client.delete(f'/api/team/members/{staff_row["id"]}', headers=owner_headers).status_code == 200
    res = client.get('/api/receipts/', headers=_headers(app, shop['staff'], shop['owner']))
    assert res.status_code == 403 and res.get_json()['code'] == 'NOT_A_MEMBER'
    # Their own account still works.
    assert client.get('/api/receipts/', headers=_headers(app, shop['staff'])).status_code == 200
    # A made-up business is not a member either, and the owner's own id is just their own books.
    assert client.get('/api/receipts/', headers=_headers(app, shop['staff'], 'not-a-uuid')).status_code == 403
    assert client.get('/api/receipts/', headers=_headers(app, shop['owner'], shop['owner'])).status_code == 200


def test_the_api_round_trip_for_invites(app, client):
    owner = _user(app, OWNER, 'Meera')
    invited = _user(app, STAFF, 'Ravi')
    owner_headers = _headers(app, owner)
    res = client.post('/api/team/invites', json={'email': STAFF, 'role': 'staff'}, headers=owner_headers)
    assert res.status_code == 201 and res.headers['Cache-Control'] == 'no-store'
    link = res.get_json()['link']
    token = link.split('#', 1)[1]
    assert '/join#' in link

    # Nobody signed in can see who invited them, and to what.
    res = client.get('/api/team/invite', headers={'X-Join-Token': token})
    assert res.status_code == 200
    assert res.get_json()['invite'] == {'business': 'Meera', 'invited_by': 'Meera', 'role': 'staff', 'email': STAFF}
    assert client.get('/api/team/invite', headers={'X-Join-Token': 'nope'}).status_code == 404

    res = client.post('/api/team/accept', json={'token': token}, headers=_headers(app, invited))
    assert res.status_code == 200 and res.get_json()['business_id'] == str(owner)
    res = client.get('/api/auth/me', headers=_headers(app, invited))
    assert res.get_json()['user']['memberships'][0]['role'] == 'staff'
    assert client.get('/api/team/invite', headers={'X-Join-Token': token}).status_code == 404

    # Staff cannot invite; the invited person can leave.
    res = client.post('/api/team/invites', json={'email': 'x@y.example', 'role': 'staff'},
                      headers=_headers(app, invited, owner))
    assert res.status_code == 403
    res = client.post('/api/team/leave', json={'business_id': str(owner)}, headers=_headers(app, invited))
    assert res.status_code == 200 and res.get_json()['memberships'] == []
    with app.app_context():
        revoke(db.session.get(User, owner), BusinessMember.query.one().id)   # already revoked; idempotent
