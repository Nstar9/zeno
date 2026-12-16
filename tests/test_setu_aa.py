"""India's bank data through the Account Aggregator, behind the provider contract.

What these hold: the AA's shape never leaks past the provider (consent in,
normalised transactions out, with Zeno's sign convention); a consent that
has lapsed is reported as such and the connection marked for renewal rather
than erroring forever; a fetch is not repeated within a day unless the
customer asks, and every fetch is written down with its cost.
"""

import json
import uuid
from datetime import datetime, timedelta

import pytest
from flask_jwt_extended import create_access_token

from models import db, BankConnection, BankFetch, BankTransaction, User
from utils.bank_providers import get_provider, providers_for_country
from utils.bank_providers.base import BankProviderError, ConsentExpired
from utils.bank_providers.setu_aa import ConsentPending, SetuAAProvider
from utils.crypto import encrypt_token

CONSENT = 'c0ffee00-1111-2222-3333-444455556666'

SESSION = {
    'id': 'sess-1', 'status': 'COMPLETED',
    'fips': [{'fipId': 'HDFC-FIP', 'accounts': [{
        'linkRefNumber': 'lnk-42', 'maskedAccNumber': 'XXXXXX1234',
        'data': {'Transactions': {'Transaction': [
            {'txnId': 'T1', 'type': 'CREDIT', 'amount': '118000.00', 'valueDate': '2026-08-10',
             'transactionTimestamp': '2026-08-10T10:15:00.000Z', 'narration': 'NEFT CR-ACME TECHNOLOGIES PVT LTD'},
            {'txnId': 'T2', 'type': 'DEBIT', 'amount': '640.00', 'valueDate': '2026-08-09',
             'transactionTimestamp': '2026-08-09T20:01:00.000Z',
             'narration': 'UPI-SWIGGY-swiggy@icici-ICIC0DC0099-123456789012-Food'},
            {'txnId': 'T2', 'type': 'DEBIT', 'amount': '640.00', 'valueDate': '2026-08-09',
             'transactionTimestamp': '2026-08-09T20:01:00.000Z', 'narration': 'duplicate row'},
            {'txnId': 'T3', 'type': 'DEBIT', 'amount': 'n/a', 'valueDate': '2026-08-09', 'narration': 'broken'},
        ]}},
    }]}],
}


class FakeSetu:
    """Canned answers for the four calls the provider makes."""

    def __init__(self, consent_status='ACTIVE', session_statuses=('COMPLETED',), session=None):
        self.consent_status = consent_status
        self.session_statuses = list(session_statuses)
        self.session = session or SESSION
        self.calls = []

    def post(self, path, body):
        self.calls.append(('POST', path, body))
        if path == '/consents':
            return {'id': CONSENT, 'url': f'https://anumati.setu.co/approve/{CONSENT}', 'status': 'PENDING'}
        if path == '/sessions':
            return {'id': 'sess-1', 'status': 'PENDING'}
        raise AssertionError(path)

    def get(self, path):
        self.calls.append(('GET', path, None))
        if path.startswith('/consents/'):
            return {'id': CONSENT, 'status': self.consent_status,
                    'detail': {'consentExpiry': '2027-09-15T00:00:00Z', 'fips': [{'fipId': 'HDFC-FIP', 'name': 'HDFC Bank'}]}}
        if path.startswith('/sessions/'):
            status = self.session_statuses.pop(0) if len(self.session_statuses) > 1 else self.session_statuses[0]
            if status == 'COMPLETED':
                return self.session
            return {'id': 'sess-1', 'status': status}
        raise AssertionError(path)


def _provider(**kw):
    return SetuAAProvider(http=FakeSetu(**kw), sleep=lambda _s: None)


def test_the_vua_is_the_mobile_number_at_the_aggregator():
    assert SetuAAProvider.vua_for('+91 98765 43210') == '9876543210@onemoney'
    assert SetuAAProvider.vua_for('9876543210', 'finvu') == '9876543210@finvu'
    with pytest.raises(BankProviderError, match='10-digit'):
        SetuAAProvider.vua_for('12345')


def test_connecting_is_a_consent_that_must_be_approved_first():
    provider = _provider(consent_status='PENDING')
    start = provider.begin_connection(uuid.uuid4(), mobile='9876543210')
    assert start.kind == 'redirect' and start.value.startswith('https://anumati.setu.co/')
    assert start.extra['consent_id'] == CONSENT
    body = provider.http.calls[0][2]
    assert body['vua'] == '9876543210@onemoney' and body['consentDuration'] == {'unit': 'MONTH', 'value': 12}
    with pytest.raises(ConsentPending):
        provider.complete_connection({'consent_id': CONSENT})

    approved = _provider(consent_status='ACTIVE').complete_connection({'consent_id': CONSENT})
    assert approved.external_item_id == f'setu:{CONSENT}' and approved.institution_name == 'HDFC Bank'
    creds = json.loads(approved.credentials)
    assert creds['consent_id'] == CONSENT and creds['expires_at'].startswith('2027-09-15')

    with pytest.raises(BankProviderError, match='not approved'):
        _provider(consent_status='REJECTED').complete_connection({'consent_id': CONSENT})


def test_a_session_becomes_transactions_in_zenos_shape():
    provider = _provider(session_statuses=('PENDING', 'COMPLETED'))
    creds = json.dumps({'consent_id': CONSENT, 'expires_at': '2027-01-01T00:00:00', 'from': '2025-09-15'})
    result = provider.sync(creds)
    assert [(t.amount, t.date.isoformat(), t.merchant_name) for t in result.added] == [
        (-118000.0, '2026-08-10', 'ACME TECHNOLOGIES PVT LTD'),
        (640.0, '2026-08-09', 'SWIGGY'),
    ]
    assert result.added[0].currency == 'INR'
    assert result.added[0].external_id == f'setu:{CONSENT}:lnk-42:T1'
    assert json.loads(result.cursor)['fetched_to'] == datetime.utcnow().date().isoformat()
    # The data range asked for came from the credentials, and the poll waited.
    session_request = next(c for c in provider.http.calls if c[1] == '/sessions')[2]
    assert session_request['dataRange']['from'].startswith('2025-09-15')

    # A second sync starts a few days before the last fetch, not from the beginning.
    again = _provider()
    again.sync(creds, result.cursor)
    request = next(c for c in again.http.calls if c[1] == '/sessions')[2]
    assert request['dataRange']['from'] > '2026-01-01'


def test_a_session_still_pending_is_kept_for_the_next_sync_not_paid_for_twice():
    provider = _provider(session_statuses=('PENDING',))
    creds = json.dumps({'consent_id': CONSENT, 'expires_at': '2027-01-01T00:00:00', 'from': '2025-09-15'})
    result = provider.sync(creds)
    assert result.added == [] and json.loads(result.cursor)['pending_session'] == 'sess-1'
    sessions_created = [c for c in provider.http.calls if c[0] == 'POST' and c[1] == '/sessions']
    assert len(sessions_created) == 1

    later = _provider(session_statuses=('COMPLETED',))
    result = later.sync(creds, result.cursor)
    assert len(result.added) == 2
    assert not [c for c in later.http.calls if c[0] == 'POST']      # collected, not re-created


def test_an_expired_consent_is_reported_not_retried():
    provider = _provider()
    creds = json.dumps({'consent_id': CONSENT, 'expires_at': '2026-01-01T00:00:00', 'from': '2025-09-15'})
    with pytest.raises(ConsentExpired):
        provider.sync(creds)
    assert provider.http.calls == []     # nothing was fetched, nothing was billed


def test_the_provider_serves_india_only_when_configured(monkeypatch):
    monkeypatch.delenv('SETU_AA_CLIENT_ID', raising=False)
    monkeypatch.delenv('SETU_AA_CLIENT_SECRET', raising=False)
    assert [p.id for p in providers_for_country('IN')] == ['file']
    monkeypatch.setenv('SETU_AA_CLIENT_ID', 'id')
    monkeypatch.setenv('SETU_AA_CLIENT_SECRET', 'secret')
    assert [p.id for p in providers_for_country('IN')] == ['setu_aa', 'file']
    assert 'setu_aa' not in [p.id for p in providers_for_country('US')]
    assert get_provider('setu_aa').min_sync_interval == timedelta(days=1)


# --- the sync path -----------------------------------------------------------

def _connection(app, user_id, last_synced_at=None, expires='2027-01-01T00:00:00'):
    with app.app_context():
        conn = BankConnection(
            user_id=user_id, provider='setu_aa', external_item_id=f'setu:{uuid.uuid4()}',
            access_token_encrypted=encrypt_token(json.dumps({'consent_id': CONSENT, 'expires_at': expires, 'from': '2025-09-15'})),
            institution_name='HDFC Bank', last_synced_at=last_synced_at,
        )
        db.session.add(conn)
        db.session.commit()
        return conn.id


def test_a_paid_provider_is_fetched_once_a_day_and_every_fetch_is_written_down(app, paid_user, monkeypatch):
    from routes import bank
    from utils.bank_providers import _BY_ID

    monkeypatch.setenv('SETU_AA_FETCH_COST_INR', '5')
    fake = _provider()
    monkeypatch.setitem(_BY_ID, 'setu_aa', fake)
    conn_id = _connection(app, paid_user, last_synced_at=datetime.utcnow() - timedelta(hours=2))
    with app.app_context():
        conn = db.session.get(BankConnection, conn_id)
        assert bank._sync_connection(conn) == 0             # synced two hours ago: not again
        assert BankFetch.query.count() == 0
        assert bank._sync_connection(conn, force=True) == 2  # the customer asked
        fetch = BankFetch.query.one()
        assert (fetch.provider, fetch.transactions_added, float(fetch.cost), fetch.currency, fetch.forced, fetch.outcome) == \
            ('setu_aa', 2, 5.0, 'INR', True, 'ok')
        assert BankTransaction.query.filter_by(user_id=paid_user).count() == 2
        assert json.loads(conn.sync_cursor)['fetched_to']


def test_an_expired_consent_marks_the_connection_for_renewal(app, paid_user, client, monkeypatch):
    from utils.bank_providers import _BY_ID

    monkeypatch.setitem(_BY_ID, 'setu_aa', _provider())
    conn_id = _connection(app, paid_user, expires='2026-01-01T00:00:00')
    with app.app_context():
        token = create_access_token(identity=str(paid_user))
    res = client.post('/api/bank/sync', headers={'Authorization': f'Bearer {token}'})
    assert res.status_code == 200
    assert res.get_json()['errors'][0]['code'] == 'CONSENT_EXPIRED'
    with app.app_context():
        conn = db.session.get(BankConnection, conn_id)
        assert conn.status == 'consent_expired'
        assert BankFetch.query.one().outcome == 'consent_expired'


def test_the_admin_sees_what_bank_data_costs(app, paid_user, client, monkeypatch):
    monkeypatch.setenv('ADMIN_EMAILS', 'founder@zeno.test')
    with app.app_context():
        founder = User(email='founder@zeno.test', full_name='Founder')
        founder.set_password('TestPassword123')
        db.session.add(founder)
        db.session.add(BankFetch(user_id=paid_user, provider='setu_aa', transactions_added=3, cost=5, currency='INR'))
        db.session.add(BankFetch(user_id=paid_user, provider='setu_aa', transactions_added=0, cost=5, currency='INR', outcome='consent_expired'))
        db.session.commit()
        token = create_access_token(identity=str(founder.id))
    res = client.get('/api/admin/bank-fetches?days=7', headers={'Authorization': f'Bearer {token}'})
    assert res.status_code == 200
    body = res.get_json()
    assert body['providers'] == [{'provider': 'setu_aa', 'fetches': 2, 'transactions': 3, 'cost': 10.0,
                                  'currency': 'INR', 'errors': 0, 'consent_expired': 1}]
    assert body['customers'][0]['cost'] == 10.0
