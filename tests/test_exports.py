"""Tests for receipt export endpoints."""

from datetime import date

from models import Receipt, User, db


def _make_receipt(app, user_id, **kwargs):
    with app.app_context():
        r = Receipt(
            user_id=user_id,
            vendor_name=kwargs.get('vendor_name', 'Coffee Shop'),
            amount=kwargs.get('amount', 12.50),
            currency='USD',
            transaction_date=kwargs.get('transaction_date', date(2026, 3, 15)),
            category=kwargs.get('category', 'Meals & Entertainment'),
            notes=kwargs.get('notes', ''),
            image_url=kwargs.get('image_url', ''),
        )
        db.session.add(r)
        db.session.commit()


def _pro_user(app, test_user):
    with app.app_context():
        user = db.session.get(User, test_user)
        user.subscription_status = 'active'
        db.session.commit()


def test_export_requires_auth(client):
    assert client.post('/api/exports/excel', json={}).status_code == 401


def test_formatted_exports_require_a_paid_plan(app, client, test_user, auth_headers):
    _make_receipt(app, test_user)
    for path in ('/api/exports/excel', '/api/exports/pdf'):
        resp = client.post(path, json={}, headers=auth_headers)
        assert resp.status_code == 403
        body = resp.get_json()
        assert body['code'] == 'PLAN_REQUIRED'
        assert body['required_tier'] == 'tax'


def test_csv_export_is_free(app, client, test_user, auth_headers):
    """Plain CSV is the user's own data. We never hold it hostage."""
    _make_receipt(app, test_user, vendor_name='Adobe', amount=52.99)

    resp = client.post('/api/exports/csv', json={}, headers=auth_headers)
    assert resp.status_code == 200
    assert 'Adobe' in resp.get_data(as_text=True)


def test_excel_export_pro(app, client, test_user, auth_headers):
    _pro_user(app, test_user)
    _make_receipt(app, test_user, vendor_name='Adobe', amount=52.99, category='Software & Subscriptions')
    _make_receipt(app, test_user, vendor_name='Uber', amount=24.00, category='Travel')

    resp = client.post('/api/exports/excel', json={'date_from': '2026-01-01'}, headers=auth_headers)
    assert resp.status_code == 200
    assert 'spreadsheetml' in resp.content_type
    assert resp.data[:2] == b'PK'  # xlsx zip signature
    assert 'zeno-expenses' in resp.headers.get('Content-Disposition', '')


def test_csv_export_includes_schedule_c(app, client, test_user, auth_headers):
    _pro_user(app, test_user)
    _make_receipt(app, test_user, amount=100, category='Meals & Entertainment')

    resp = client.post('/api/exports/csv', json={}, headers=auth_headers)
    assert resp.status_code == 200
    body = resp.data.decode('utf-8-sig')
    assert 'Schedule C Line' in body
    assert '24b' in body
    assert '50' in body  # deductible %


def test_pdf_export_pro(app, client, test_user, auth_headers):
    _pro_user(app, test_user)
    _make_receipt(app, test_user)

    resp = client.post('/api/exports/pdf', json={}, headers=auth_headers)
    assert resp.status_code == 200
    assert resp.data[:4] == b'%PDF'


def test_export_empty_returns_404(app, client, test_user, auth_headers):
    _pro_user(app, test_user)
    resp = client.post('/api/exports/csv', json={}, headers=auth_headers)
    assert resp.status_code == 404
