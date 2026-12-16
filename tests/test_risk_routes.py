"""
Integration tests for routes/risk.py, running against a real Postgres test
database (see tests/conftest.py).
"""
LOW_RISK_EVENT = {
    'external_event_id': 'evt-low-1',
    'amount': 42.50,
    'currency': 'USD',
    'merchant_category': 'retail',
    'country': 'US',
    'channel': 'card_present',
    'device_id': 'device-abc',
    'occurred_at': '2026-06-01T10:00:00Z',
    'narrative': 'coffee shop',
}

HIGH_RISK_EVENT = {
    'external_event_id': 'evt-high-1',
    'amount': 12500,
    'currency': 'USD',
    'merchant_category': 'crypto_exchange',
    'country': 'RU',
    'channel': 'wire',
    'occurred_at': '2026-06-02T10:00:00Z',
}


def test_create_event_requires_auth(client):
    resp = client.post('/api/risk/events', json=LOW_RISK_EVENT)
    assert resp.status_code == 401


def test_create_event_rejects_missing_amount(client, auth_headers):
    bad_event = {**LOW_RISK_EVENT}
    bad_event.pop('amount')
    bad_event['external_event_id'] = 'evt-bad-1'
    resp = client.post('/api/risk/events', json=bad_event, headers=auth_headers)
    assert resp.status_code == 400
    assert 'amount' in resp.get_json()['error']


def test_create_event_rejects_invalid_channel(client, auth_headers):
    bad_event = {**LOW_RISK_EVENT, 'channel': 'carrier_pigeon', 'external_event_id': 'evt-bad-2'}
    resp = client.post('/api/risk/events', json=bad_event, headers=auth_headers)
    assert resp.status_code == 400
    assert 'channel' in resp.get_json()['error']


def test_create_low_risk_event_allows_and_opens_no_case(client, auth_headers):
    resp = client.post('/api/risk/events', json=LOW_RISK_EVENT, headers=auth_headers)
    assert resp.status_code == 201
    body = resp.get_json()
    assert body['score']['decision'] == 'allow'
    assert body['case'] is None


def test_create_high_risk_event_opens_a_case(client, auth_headers):
    resp = client.post('/api/risk/events', json=HIGH_RISK_EVENT, headers=auth_headers)
    assert resp.status_code == 201
    body = resp.get_json()
    assert body['score']['decision'] == 'review'
    assert body['case'] is not None
    assert body['case']['status'] == 'open'


def test_reingesting_same_external_id_is_idempotent(client, auth_headers):
    first = client.post('/api/risk/events', json=HIGH_RISK_EVENT, headers=auth_headers)
    assert first.status_code == 201
    first_event_id = first.get_json()['event']['id']

    second = client.post('/api/risk/events', json=HIGH_RISK_EVENT, headers=auth_headers)
    assert second.status_code == 200
    assert second.get_json()['event']['id'] == first_event_id

    listing = client.get('/api/risk/events', headers=auth_headers)
    assert listing.get_json()['total'] == 1


def test_batch_ingest_partial_failure(client, auth_headers):
    payload = {
        'events': [
            LOW_RISK_EVENT,
            {**HIGH_RISK_EVENT, 'external_event_id': 'evt-high-2', 'channel': 'not_a_real_channel'},
        ]
    }
    resp = client.post('/api/risk/events/batch', json=payload, headers=auth_headers)
    assert resp.status_code == 201
    body = resp.get_json()
    assert body['ingested'] == 1
    assert len(body['results']) == 2
    assert 'error' in body['results'][1]


def test_list_events_filters_by_decision(client, auth_headers):
    client.post('/api/risk/events', json=LOW_RISK_EVENT, headers=auth_headers)
    client.post('/api/risk/events', json=HIGH_RISK_EVENT, headers=auth_headers)

    resp = client.get('/api/risk/events?decision=review', headers=auth_headers)
    body = resp.get_json()
    assert body['total'] == 1
    assert body['events'][0]['score']['decision'] == 'review'


def test_list_cases_and_get_case_detail(client, auth_headers):
    create_resp = client.post('/api/risk/events', json=HIGH_RISK_EVENT, headers=auth_headers)
    case_id = create_resp.get_json()['case']['id']

    listing = client.get('/api/risk/cases', headers=auth_headers)
    assert listing.get_json()['total'] == 1

    detail = client.get(f'/api/risk/cases/{case_id}', headers=auth_headers)
    assert detail.status_code == 200
    detail_body = detail.get_json()
    assert detail_body['event']['external_event_id'] == HIGH_RISK_EVENT['external_event_id']
    assert detail_body['feedback'] == []


def test_update_case_status(client, auth_headers):
    create_resp = client.post('/api/risk/events', json=HIGH_RISK_EVENT, headers=auth_headers)
    case_id = create_resp.get_json()['case']['id']

    resp = client.patch(f'/api/risk/cases/{case_id}', json={'status': 'closed'}, headers=auth_headers)
    assert resp.status_code == 200
    assert resp.get_json()['case']['status'] == 'closed'
    assert resp.get_json()['case']['closed_at'] is not None


def test_update_case_rejects_invalid_status(client, auth_headers):
    create_resp = client.post('/api/risk/events', json=HIGH_RISK_EVENT, headers=auth_headers)
    case_id = create_resp.get_json()['case']['id']

    resp = client.patch(f'/api/risk/cases/{case_id}', json={'status': 'archived'}, headers=auth_headers)
    assert resp.status_code == 400


def test_submit_feedback_escalate_moves_case_to_in_review(client, auth_headers):
    create_resp = client.post('/api/risk/events', json=HIGH_RISK_EVENT, headers=auth_headers)
    case_id = create_resp.get_json()['case']['id']

    resp = client.post(
        f'/api/risk/cases/{case_id}/feedback',
        json={'action': 'escalate', 'notes': 'needs a second pair of eyes'},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    assert resp.get_json()['feedback']['action'] == 'escalate'

    case_detail = client.get(f'/api/risk/cases/{case_id}', headers=auth_headers)
    assert case_detail.get_json()['status'] == 'in_review'
    assert len(case_detail.get_json()['feedback']) == 1


def test_submit_feedback_rejects_invalid_action(client, auth_headers):
    create_resp = client.post('/api/risk/events', json=HIGH_RISK_EVENT, headers=auth_headers)
    case_id = create_resp.get_json()['case']['id']

    resp = client.post(
        f'/api/risk/cases/{case_id}/feedback',
        json={'action': 'maybe'},
        headers=auth_headers,
    )
    assert resp.status_code == 400


def test_cases_are_scoped_to_the_owning_user(client, auth_headers, app):
    from flask_jwt_extended import create_access_token
    from models import db, User

    create_resp = client.post('/api/risk/events', json=HIGH_RISK_EVENT, headers=auth_headers)
    case_id = create_resp.get_json()['case']['id']

    with app.app_context():
        other_user = User(email='other-user@example.com', full_name='Other User')
        other_user.set_password('AnotherPassword123')
        db.session.add(other_user)
        db.session.commit()
        other_token = create_access_token(identity=str(other_user.id))

    other_headers = {'Authorization': f'Bearer {other_token}'}
    resp = client.get(f'/api/risk/cases/{case_id}', headers=other_headers)
    assert resp.status_code == 404
