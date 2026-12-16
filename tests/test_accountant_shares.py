"""Sharing a year of books with an accountant.

A shared link is a key to someone's finances. These tests hold it to that:
shown once and stored as a hash, one year and nothing else, every use on the
record without keeping anyone's address, and dead the moment it is turned off,
expires, or the owner stops paying. And the page and the workbook must agree,
because an accountant who finds two different totals trusts neither.
"""

import hashlib
import uuid
from datetime import date, datetime, timedelta
from io import BytesIO

import pytest
from flask_jwt_extended import create_access_token
from openpyxl import load_workbook

from models import (
    db, AccountantShare, AccountantShareView, BankConnection, BankTransaction, ClosePeriod, Receipt, User,
)
from utils.accountant_package import year_in_books
from utils.crypto import encrypt_token

YEAR = 2026


@pytest.fixture
def owner(app, test_user):
    """A Zeno Tax customer with a year that has income, receipts and loose ends."""
    with app.app_context():
        user = db.session.get(User, test_user)
        user.full_name, user.subscription_status, user.plan_tier = 'Maya Rao', 'active', 'tax'
        conn = BankConnection(user_id=test_user, external_item_id=f'i-{uuid.uuid4()}',
                              access_token_encrypted=encrypt_token('t'), institution_name='Bank')
        db.session.add(conn)
        db.session.flush()
        db.session.add_all([
            Receipt(user_id=test_user, vendor_name='Adobe', amount=54.99, category='Software & Subscriptions',
                    currency='USD', transaction_date=date(YEAR, 3, 10), processing_status='manual',
                    is_verified=True, image_url=f'{test_user}/adobe-secret-key.jpg'),
            Receipt(user_id=test_user, vendor_name='Client lunch', amount=80.00, category='Meals & Entertainment',
                    currency='USD', transaction_date=date(YEAR, 4, 2), processing_status='manual'),
            BankTransaction(user_id=test_user, connection_id=conn.id, provider='plaid',
                            external_transaction_id=f't-{uuid.uuid4()}', name='STRIPE TRANSFER',
                            amount=-4200.00, date=date(YEAR, 3, 12), flow_type='income', flow_source='user'),
            BankTransaction(user_id=test_user, connection_id=conn.id, provider='plaid',
                            external_transaction_id=f't-{uuid.uuid4()}', name='UNKNOWN SHOP',
                            amount=120.00, date=date(YEAR, 5, 1), match_status='unmatched'),
            ClosePeriod(user_id=test_user, period_start=date(YEAR, 3, 1), period_end=date(YEAR, 3, 31),
                        status='closed', closed_at=datetime(YEAR, 4, 20),
                        snapshot={'income': 4200.0, 'expenses': 54.99}),
        ])
        db.session.commit()
    return test_user


def _share(client, headers, **body):
    return client.post('/api/accountant-shares', headers=headers,
                       json={'year': YEAR, 'label': 'Priya, CPA', **body})


def _token(link):
    return link.split('#', 1)[1]


def _h(token, ip='203.0.113.7', agent='AccountantBrowser/1.0'):
    return {'X-Share-Token': token, 'X-Forwarded-For': ip, 'User-Agent': agent}


# --- making links ----------------------------------------------------------------

def test_sharing_is_part_of_zeno_tax(client, auth_headers):
    response = _share(client, auth_headers)
    assert response.status_code == 403 and response.json['required_tier'] == 'tax'


@pytest.mark.parametrize('body', [
    {'label': ''}, {'label': ' x '}, {'year': 1999}, {'year': datetime.utcnow().year + 1},
    {'year': 'last year'}, {'days': 0}, {'days': 91}, {'days': 'soon'},
])
def test_a_link_needs_a_label_a_real_year_and_a_sane_length(client, auth_headers, owner, body):
    response = _share(client, auth_headers, **body)
    assert response.status_code == 400 and response.json['code'] == 'SHARE_NOT_ALLOWED'


def test_the_link_is_shown_once_and_only_its_hash_is_kept(app, client, auth_headers, owner):
    created = _share(client, auth_headers)
    assert created.status_code == 201 and created.headers['Cache-Control'] == 'no-store'
    token = _token(created.json['link'])
    assert '/accountant#' in created.json['link'] and len(token) >= 43

    listed = client.get('/api/accountant-shares', headers=auth_headers)
    assert token not in listed.get_data(as_text=True) and 'link' not in listed.json['shares'][0]
    with app.app_context():
        assert AccountantShare.query.one().token_hash == hashlib.sha256(token.encode()).hexdigest()


def test_at_most_ten_links_are_open_at_once(client, auth_headers, owner):
    ids = [_share(client, auth_headers, label=f'Accountant {n}').json['share']['id'] for n in range(10)]
    assert _share(client, auth_headers).status_code == 400
    client.delete(f'/api/accountant-shares/{ids[0]}', headers=auth_headers)
    assert _share(client, auth_headers).status_code == 201


# --- what the accountant sees -------------------------------------------------------

def test_the_accountant_sees_the_year_and_nothing_else(app, client, auth_headers, owner):
    token = _token(_share(client, auth_headers).json['link'])
    response = client.get('/api/shared/books', headers=_h(token))
    assert response.status_code == 200
    assert response.headers['Cache-Control'] == 'no-store' and response.headers['Referrer-Policy'] == 'no-referrer'

    books = response.json
    assert books['prepared_for'] == 'Maya Rao' and books['year'] == YEAR
    assert books['summary']['business_income'] == 4200.0
    assert books['summary']['receipts'] == 2 and books['summary']['with_document'] == 1
    assert books['closed_months'] == [{'month': 'March', 'closed_at': '2026-04-20T00:00:00Z',
                                       'income': 4200.0, 'expenses': 54.99}]
    assert any(n['what'] == 'Charge with no receipt' for n in books['needs_attention'])

    body = response.get_data(as_text=True)
    assert 'risk-test-user@example.com' not in body          # no account details
    assert 'adobe-secret-key' not in body                    # no storage keys
    assert str(owner) not in body                            # no ids


def test_the_page_and_the_workbook_agree(app, client, auth_headers, owner):
    token = _token(_share(client, auth_headers).json['link'])
    page = client.get('/api/shared/books', headers=_h(token)).json['summary']
    workbook = client.get('/api/shared/books.xlsx', headers=_h(token))
    assert workbook.status_code == 200
    assert workbook.headers['Content-Type'].startswith('application/vnd.openxmlformats')

    sheet = load_workbook(BytesIO(workbook.data))['Summary']
    assert (sheet['B7'].value, sheet['B8'].value, sheet['B9'].value, sheet['B10'].value) == \
        (page['business_income'], page['total_expenses'], page['potential_deductions'], page['net_profit'])
    with app.app_context():
        assert year_in_books(db.session.get(User, owner), YEAR)['net_profit'] == page['net_profit']


def test_receipts_come_with_short_lived_document_links(client, auth_headers, owner):
    token = _token(_share(client, auth_headers).json['link'])
    page = client.get('/api/shared/receipts', headers=_h(token)).json
    assert page['total'] == 2 and page['page'] == 1
    adobe = next(r for r in page['receipts'] if r['vendor'] == 'Adobe')
    lunch = next(r for r in page['receipts'] if r['vendor'] == 'Client lunch')
    assert adobe['document_url'] and lunch['document_url'] is None
    assert 'document' not in adobe
    assert client.get('/api/shared/receipts?page=nonsense', headers=_h(token)).json['page'] == 1


def test_every_use_is_recorded_without_keeping_anyones_address(app, client, auth_headers, owner):
    token = _token(_share(client, auth_headers).json['link'])
    client.get('/api/shared/books', headers=_h(token, ip='203.0.113.7'))
    client.get('/api/shared/books', headers=_h(token, ip='198.51.100.23'))
    client.get('/api/shared/books.xlsx', headers=_h(token, ip='198.51.100.23'))

    share = client.get('/api/accountant-shares', headers=auth_headers).json['shares'][0]
    assert (share['opened'], share['downloads'], share['visitors']) == (2, 1, 2)
    assert share['last_viewed_at']

    with app.app_context():
        for view in AccountantShareView.query.all():
            stored = ' '.join(str(v) for v in (view.visitor, view.user_agent, view.action))
            assert '203.0.113.7' not in stored and '198.51.100.23' not in stored
            assert len(view.visitor) == 16


# --- when a link stops working --------------------------------------------------------

def test_unknown_missing_and_oversized_tokens_look_the_same(client, auth_headers, owner):
    _share(client, auth_headers)
    assert client.get('/api/shared/books').status_code == 404
    assert client.get('/api/shared/books', headers={'X-Share-Token': 'not-a-real-token'}).status_code == 404
    assert client.get('/api/shared/books', headers={'X-Share-Token': 'x' * 500}).status_code == 404


def test_a_link_stops_working_when_turned_off_expired_or_unpaid(app, client, auth_headers, owner):
    first = _share(client, auth_headers).json
    token = _token(first['link'])
    turned_off = client.delete(f'/api/accountant-shares/{first["share"]["id"]}', headers=auth_headers)
    assert turned_off.json['share']['status'] == 'revoked'
    gone = client.get('/api/shared/books', headers=_h(token))
    assert gone.status_code == 410 and gone.json['code'] == 'SHARE_GONE'

    second = _token(_share(client, auth_headers).json['link'])
    with app.app_context():
        share = AccountantShare.query.filter_by(revoked_at=None).one()
        share.expires_at = datetime.utcnow() - timedelta(minutes=1)
        db.session.commit()
    assert client.get('/api/shared/books.xlsx', headers=_h(second)).status_code == 410

    third = _token(_share(client, auth_headers).json['link'])
    with app.app_context():
        db.session.get(User, owner).subscription_status = 'canceled'
        db.session.commit()
    assert client.get('/api/shared/receipts', headers=_h(third)).status_code == 410


def test_only_the_owner_sees_or_turns_off_a_link(app, client, auth_headers, owner):
    share_id = _share(client, auth_headers).json['share']['id']
    with app.app_context():
        other = User(email='someone@else.dev', full_name='Other', subscription_status='active', plan_tier='tax')
        db.session.add(other)
        db.session.commit()
        other_headers = {'Authorization': f'Bearer {create_access_token(identity=str(other.id))}'}

    assert client.delete(f'/api/accountant-shares/{share_id}', headers=other_headers).status_code == 404
    assert client.get(f'/api/accountant-shares/{share_id}/views', headers=other_headers).status_code == 404
    assert client.get('/api/accountant-shares', headers=other_headers).json['shares'] == []
    assert client.get(f'/api/accountant-shares/{share_id}/views', headers=auth_headers).json['views'] == []


def test_the_browser_may_send_the_share_token(client):
    response = client.options('/api/shared/books', headers={
        'Origin': 'http://localhost:5173',
        'Access-Control-Request-Method': 'GET',
        'Access-Control-Request-Headers': 'x-share-token',
    })
    assert 'x-share-token' in response.headers.get('Access-Control-Allow-Headers', '').lower()
