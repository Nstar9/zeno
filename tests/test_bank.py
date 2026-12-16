"""Tests for bank connections, transaction sync, and receipt matching."""

from datetime import date, timedelta
from unittest.mock import patch

from models import db, BankConnection, BankTransaction, Receipt
from utils.crypto import encrypt_token
from utils.transaction_matcher import score_pair, match_user_transactions


TODAY = date(2026, 7, 10)


def _make_receipt(app, user_id, **kwargs):
    with app.app_context():
        r = Receipt(
            user_id=user_id,
            vendor_name=kwargs.get('vendor_name', 'Vendor'),
            amount=kwargs.get('amount', 100),
            currency='USD',
            transaction_date=kwargs.get('transaction_date', TODAY),
            category=kwargs.get('category', 'Other'),
            is_verified=True,
            image_url='',
        )
        db.session.add(r)
        db.session.commit()
        return r.id


def _make_connection(app, user_id):
    with app.app_context():
        c = BankConnection(
            user_id=user_id,
            external_item_id=f'item-{user_id}',
            access_token_encrypted=encrypt_token('access-sandbox-123'),
            institution_name='Chase',
        )
        db.session.add(c)
        db.session.commit()
        return c.id


def _make_txn(app, user_id, connection_id, **kwargs):
    with app.app_context():
        t = BankTransaction(
            user_id=user_id,
            connection_id=connection_id,
            external_transaction_id=kwargs.get('external_transaction_id', f'txn-{db.session.query(BankTransaction).count()}'),
            name=kwargs.get('name', 'CARD PURCHASE'),
            merchant_name=kwargs.get('merchant_name', 'Vendor'),
            amount=kwargs.get('amount', 100),
            date=kwargs.get('date', TODAY),
        )
        db.session.add(t)
        db.session.commit()
        return t.id


# ---- matcher unit behavior ------------------------------------------------

def test_exact_match_scores_high(app, test_user):
    receipt_id = _make_receipt(app, test_user, vendor_name='Harbor & Vine', amount=326.40)
    conn_id = _make_connection(app, test_user)
    txn_id = _make_txn(app, test_user, conn_id, merchant_name='Harbor & Vine', amount=326.40)
    with app.app_context():
        txn = db.session.get(BankTransaction, txn_id)
        receipt = db.session.get(Receipt, receipt_id)
        assert score_pair(txn, receipt) >= 0.95


def test_amount_mismatch_scores_zero(app, test_user):
    receipt_id = _make_receipt(app, test_user, amount=50)
    conn_id = _make_connection(app, test_user)
    txn_id = _make_txn(app, test_user, conn_id, amount=90)
    with app.app_context():
        assert score_pair(
            db.session.get(BankTransaction, txn_id),
            db.session.get(Receipt, receipt_id),
        ) == 0.0


def test_match_user_transactions_links_and_flags(app, test_user):
    conn_id = _make_connection(app, test_user)
    # A charge with a matching receipt
    _make_receipt(app, test_user, vendor_name='Adobe', amount=54.99)
    _make_txn(app, test_user, conn_id, merchant_name='Adobe', amount=54.99,
              external_transaction_id='txn-adobe')
    # A charge with no receipt at all -> stays unmatched (the "catch")
    _make_txn(app, test_user, conn_id, merchant_name='Uber', amount=24.80,
              external_transaction_id='txn-uber')

    with app.app_context():
        result = match_user_transactions(test_user)
        assert result == {'matched': 1, 'unmatched': 1}
        adobe = BankTransaction.query.filter_by(external_transaction_id='txn-adobe').one()
        uber = BankTransaction.query.filter_by(external_transaction_id='txn-uber').one()
        assert adobe.match_status == 'matched'
        assert adobe.matched_receipt_id is not None
        assert uber.match_status == 'unmatched'


def test_one_receipt_matches_only_one_transaction(app, test_user):
    conn_id = _make_connection(app, test_user)
    _make_receipt(app, test_user, vendor_name='Uber', amount=24.80)
    _make_txn(app, test_user, conn_id, merchant_name='Uber', amount=24.80,
              external_transaction_id='txn-uber-1')
    _make_txn(app, test_user, conn_id, merchant_name='Uber', amount=24.80,
              external_transaction_id='txn-uber-2', date=TODAY + timedelta(days=1))

    with app.app_context():
        result = match_user_transactions(test_user)
        assert result['matched'] == 1
        assert result['unmatched'] == 1


# ---- routes ----------------------------------------------------------------

def test_link_token_requires_auth(client):
    assert client.post('/api/bank/link-token').status_code == 401


def test_without_plaid_the_customer_is_offered_statement_upload(
    client, auth_headers, paid_user, monkeypatch
):
    """The fallback is the point of the provider layer.

    Previously an unconfigured Plaid meant a 503 and a dead end. Now the
    customer is handed the tier that works everywhere instead -- which is also
    what someone in a country Plaid does not serve gets.
    """
    monkeypatch.delenv('PLAID_CLIENT_ID', raising=False)
    monkeypatch.delenv('PLAID_SECRET', raising=False)

    resp = client.post('/api/bank/link-token', headers=auth_headers)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body['provider'] == 'file'
    assert body['kind'] == 'upload'
    assert body['guidance']


def test_asking_for_an_unconfigured_provider_by_name_still_503s(
    client, auth_headers, paid_user, monkeypatch
):
    """Falling back is right when we chose the provider; silently substituting
    one the caller explicitly asked against would not be."""
    monkeypatch.delenv('PLAID_CLIENT_ID', raising=False)
    monkeypatch.delenv('PLAID_SECRET', raising=False)

    resp = client.post('/api/bank/link-token?provider=plaid', headers=auth_headers)
    assert resp.status_code == 503
    assert resp.get_json()['fallback'] == 'file'


def test_exchange_stores_connection_and_syncs(app, client, test_user, auth_headers, paid_user):
    fake_sync = {
        'added': [{
            'plaid_transaction_id': 'txn-1',
            'name': 'UBER TRIP HELP.UBER.COM',
            'merchant_name': 'Uber',
            'amount': 24.80,
            'iso_currency': 'USD',
            'date': TODAY,
            'pending': False,
        }],
        'removed': [],
        'cursor': 'cursor-1',
    }
    # Patched on utils.plaid_client, because the route now reaches Plaid
    # through the provider contract rather than importing it directly.
    with patch('utils.plaid_client.exchange_public_token',
               return_value=('access-sandbox-xyz', 'item-xyz')), \
         patch('utils.plaid_client.sync_transactions', return_value=fake_sync):
        resp = client.post('/api/bank/exchange', headers=auth_headers,
                           json={'public_token': 'public-sandbox-abc',
                                 'institution_name': 'Chase'})
    assert resp.status_code == 201
    data = resp.get_json()
    assert data['transactions_added'] == 1
    assert data['connection']['institution_name'] == 'Chase'

    with app.app_context():
        conn = BankConnection.query.filter_by(external_item_id='item-xyz').one()
        # Token must be encrypted at rest
        assert 'access-sandbox-xyz' not in conn.access_token_encrypted
        assert conn.sync_cursor == 'cursor-1'
        assert BankTransaction.query.filter_by(user_id=test_user).count() == 1


def test_unmatched_transactions_endpoint(app, client, test_user, auth_headers):
    conn_id = _make_connection(app, test_user)
    _make_txn(app, test_user, conn_id, merchant_name='Uber', amount=24.80)
    resp = client.get('/api/bank/transactions?status=unmatched', headers=auth_headers)
    assert resp.status_code == 200
    txns = resp.get_json()['transactions']
    assert len(txns) == 1
    assert txns[0]['merchant_name'] == 'Uber'


def test_dismiss_and_manual_match(app, client, test_user, auth_headers):
    conn_id = _make_connection(app, test_user)
    txn_id = _make_txn(app, test_user, conn_id, merchant_name='Uber', amount=24.80)
    receipt_id = _make_receipt(app, test_user, vendor_name='Uber ride', amount=24.80)

    resp = client.post(f'/api/bank/transactions/{txn_id}/dismiss', headers=auth_headers)
    assert resp.status_code == 200
    assert resp.get_json()['transaction']['match_status'] == 'dismissed'

    resp = client.post(f'/api/bank/transactions/{txn_id}/match', headers=auth_headers,
                       json={'receipt_id': str(receipt_id)})
    assert resp.status_code == 200
    body = resp.get_json()['transaction']
    assert body['match_status'] == 'matched'
    assert body['matched_receipt_id'] == str(receipt_id)


def test_disconnect_removes_transactions(app, client, test_user, auth_headers):
    conn_id = _make_connection(app, test_user)
    _make_txn(app, test_user, conn_id)
    resp = client.delete(f'/api/bank/connections/{conn_id}', headers=auth_headers)
    assert resp.status_code == 200
    with app.app_context():
        assert BankConnection.query.count() == 0
        assert BankTransaction.query.count() == 0
