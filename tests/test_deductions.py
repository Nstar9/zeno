"""Tests for the Schedule C deductions endpoint (/api/stats/deductions)."""

from datetime import date

from models import db, Receipt


def _make_receipt(app, user_id, **kwargs):
    with app.app_context():
        r = Receipt(
            user_id=user_id,
            vendor_name=kwargs.get('vendor_name', 'Vendor'),
            amount=kwargs.get('amount', 100),
            currency='USD',
            transaction_date=kwargs.get('transaction_date', date(2026, 3, 1)),
            category=kwargs.get('category', 'Other'),
            is_verified=kwargs.get('is_verified', True),
            extraction_confidence=kwargs.get('extraction_confidence', None),
            is_deleted=kwargs.get('is_deleted', False),
            image_url='',
        )
        db.session.add(r)
        db.session.commit()
        return r.id


def test_deductions_requires_auth(client):
    resp = client.get('/api/stats/deductions')
    assert resp.status_code == 401


def test_deductions_empty_year(client, auth_headers):
    resp = client.get('/api/stats/deductions?year=2026', headers=auth_headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['year'] == 2026
    assert data['estimated_deductions'] == 0
    assert data['categories'] == []


def test_meals_deduct_at_fifty_percent(app, client, test_user, auth_headers):
    _make_receipt(app, test_user, category='Meals & Entertainment', amount=200)
    _make_receipt(app, test_user, category='Travel', amount=300)

    resp = client.get('/api/stats/deductions?year=2026', headers=auth_headers)
    assert resp.status_code == 200
    data = resp.get_json()

    assert data['total_expenses'] == 500.0
    # 300 travel (100%) + 100 meals (50%)
    assert data['estimated_deductions'] == 400.0
    assert data['estimated_tax_savings'] == round(400.0 * data['assumed_tax_rate'], 2)

    by_cat = {c['category']: c for c in data['categories']}
    assert by_cat['Meals & Entertainment']['deductible'] == 100.0
    assert by_cat['Meals & Entertainment']['schedule_c_line'] == '24b'
    assert by_cat['Travel']['deductible'] == 300.0
    assert by_cat['Travel']['schedule_c_line'] == '24a'


def test_unknown_category_falls_back_to_other(app, client, test_user, auth_headers):
    _make_receipt(app, test_user, category='Some Legacy Category', amount=50)

    resp = client.get('/api/stats/deductions?year=2026', headers=auth_headers)
    data = resp.get_json()
    assert data['estimated_deductions'] == 50.0
    assert data['categories'][0]['schedule_c_line'] == '27a'


def test_year_filter_and_deleted_excluded(app, client, test_user, auth_headers):
    _make_receipt(app, test_user, amount=100, transaction_date=date(2025, 6, 1))
    _make_receipt(app, test_user, amount=75, transaction_date=date(2026, 6, 1))
    _make_receipt(app, test_user, amount=999, transaction_date=date(2026, 7, 1), is_deleted=True)

    resp = client.get('/api/stats/deductions?year=2026', headers=auth_headers)
    data = resp.get_json()
    assert data['estimated_deductions'] == 75.0

    resp = client.get('/api/stats/deductions?year=2025', headers=auth_headers)
    assert resp.get_json()['estimated_deductions'] == 100.0


def test_needs_review_counts_unverified_low_confidence(app, client, test_user, auth_headers):
    # Unverified + low confidence -> needs review
    _make_receipt(app, test_user, is_verified=False, extraction_confidence=0.4)
    # Unverified + missing amount -> needs review
    _make_receipt(app, test_user, is_verified=False, amount=0, extraction_confidence=0.9)
    # Unverified + high confidence with amount -> fine
    _make_receipt(app, test_user, is_verified=False, extraction_confidence=0.95)
    # Verified manual entry -> never flagged
    _make_receipt(app, test_user, is_verified=True)

    resp = client.get('/api/stats/deductions', headers=auth_headers)
    assert resp.get_json()['needs_review_count'] == 2


def test_invalid_year_rejected(client, auth_headers):
    resp = client.get('/api/stats/deductions?year=abc', headers=auth_headers)
    assert resp.status_code == 400
