"""Tests for the account privacy endpoints (data export + account deletion)."""

import json
import uuid
from datetime import date

from models import db, User, Receipt, Budget


TEST_EMAIL = 'risk-test-user@example.com'


def _make_receipt(app, user_id, **kwargs):
    with app.app_context():
        r = Receipt(
            user_id=user_id,
            vendor_name=kwargs.get('vendor_name', 'Coffee Shop'),
            amount=kwargs.get('amount', 12.50),
            currency='USD',
            transaction_date=date(2026, 1, 1),
            category='Meals & Entertainment',
            notes=kwargs.get('notes', ''),
            image_url=kwargs.get('image_url', ''),  # empty -> no S3 call on delete
        )
        db.session.add(r)
        db.session.commit()
        db.session.refresh(r)
        return r.id


# ---- export -------------------------------------------------------------

def test_export_requires_auth(client):
    resp = client.get('/api/account/export')
    assert resp.status_code == 401


def test_export_returns_all_user_data(app, client, test_user, auth_headers):
    _make_receipt(app, test_user, vendor_name='Bookstore', amount=40)
    with app.app_context():
        db.session.add(Budget(user_id=test_user, category='Travel', amount=500, period='monthly'))
        db.session.commit()

    resp = client.get('/api/account/export', headers=auth_headers)
    assert resp.status_code == 200
    assert 'application/json' in resp.content_type
    assert 'attachment' in resp.headers.get('Content-Disposition', '')

    data = json.loads(resp.data)
    assert data['account']['email'] == TEST_EMAIL
    assert len(data['receipts']) == 1
    assert data['receipts'][0]['vendor_name'] == 'Bookstore'
    assert len(data['budgets']) == 1
    assert data['budgets'][0]['category'] == 'Travel'
    # Sanity: the export names every data section it promises.
    for section in ('receipts', 'categories', 'budgets', 'risk_events', 'risk_scores'):
        assert section in data


# ---- storage usage ------------------------------------------------------

def test_storage_requires_auth(client):
    assert client.get('/api/account/storage').status_code == 401


def test_storage_reports_real_receipt_count(app, client, test_user, auth_headers):
    _make_receipt(app, test_user)
    _make_receipt(app, test_user)
    resp = client.get('/api/account/storage', headers=auth_headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['receipt_count'] == 2
    # No S3 configured in tests -> storage falls back to 0 rather than erroring.
    assert data['storage_bytes'] == 0


# ---- deletion -----------------------------------------------------------

def test_delete_requires_auth(client):
    resp = client.delete('/api/account', json={'confirm_email': TEST_EMAIL})
    assert resp.status_code == 401


def test_delete_rejects_wrong_confirmation(app, client, test_user, auth_headers):
    resp = client.delete('/api/account', json={'confirm_email': 'wrong@example.com'}, headers=auth_headers)
    assert resp.status_code == 400
    with app.app_context():
        assert db.session.get(User, test_user) is not None  # still there


def test_delete_removes_user_and_cascades(app, client, test_user, auth_headers):
    _make_receipt(app, test_user)
    with app.app_context():
        db.session.add(Budget(user_id=test_user, category='Food', amount=100, period='monthly'))
        db.session.commit()

    resp = client.delete('/api/account', json={'confirm_email': TEST_EMAIL}, headers=auth_headers)
    assert resp.status_code == 200

    with app.app_context():
        assert db.session.get(User, test_user) is None
        assert Receipt.query.filter_by(user_id=test_user).count() == 0
        assert Budget.query.filter_by(user_id=test_user).count() == 0
