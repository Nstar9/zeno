"""The tax jurisdiction layer and the careful-language contract.

Two things are being protected here. First, that tax rules are a per-country
layer and not a hardcoded US assumption — the Operating Note's global core
depends on a second country being an addition, never a rewrite. Second, that
every number we produce is a *potential* deduction and an *estimated*
set-aside, at a disclosed rate. Overclaiming here is a trust and compliance
problem, not a copy problem.
"""

from datetime import date

import pytest

from models import db, Receipt
from utils.tax import (
    DEFAULT_JURISDICTION,
    JURISDICTIONS,
    compute_deductions,
    get_jurisdiction,
    rule_for_category,
)


# --- the jurisdiction seam -------------------------------------------------

def test_us_is_the_default_jurisdiction():
    assert DEFAULT_JURISDICTION == 'US'
    assert {'US', 'IN'} <= set(JURISDICTIONS)


def test_every_jurisdiction_has_the_full_contract():
    """The shape is the promise made to whoever adds country number three."""
    required = {
        'code', 'name', 'currency', 'form', 'line_label', 'fiscal_year_start_month',
        'payment_name', 'instalment_label', 'set_aside_rate', 'set_aside_label',
        'disclaimer', 'estimated_payment_due', 'categories', 'default_category',
    }
    for code, rules in JURISDICTIONS.items():
        assert required <= set(rules), f'{code} is missing {required - set(rules)}'
        assert rules['default_category'] in rules['categories']
        # A flat-rate country discloses the rate; a slab country computes it.
        assert rules['set_aside_rate'] is None or 0 < rules['set_aside_rate'] < 1
        assert rules['set_aside_rate'] is not None or rules['code'] == 'IN'
        for name, rule in rules['categories'].items():
            assert {'line', 'label', 'deductible'} <= set(rule), name
            assert 0 < rule['deductible'] <= 1, name


def test_unknown_jurisdiction_falls_back_rather_than_crashing():
    assert get_jurisdiction('ZZ')['code'] == 'US'
    assert get_jurisdiction(None)['code'] == 'US'


def test_unknown_category_falls_back_to_the_catch_all():
    rule = rule_for_category('Something We Have Never Seen')
    assert rule == JURISDICTIONS['US']['categories']['Other']


def test_meals_are_half_deductible():
    assert rule_for_category('Meals & Entertainment')['deductible'] == 0.5


# --- the careful-language contract ----------------------------------------

def _receipt(app, user_id, amount, category):
    with app.app_context():
        db.session.add(Receipt(
            user_id=user_id,
            vendor_name='Test Vendor',
            amount=amount,
            category=category,
            transaction_date=date(2026, 3, 1),
        ))
        db.session.commit()


def test_result_uses_potential_and_estimated_language(app, test_user):
    _receipt(app, test_user, 1000.0, 'Software & Subscriptions')

    with app.app_context():
        result = compute_deductions(test_user, 2026)

    assert result['potential_deductions'] == 1000.0
    assert result['estimated_tax_set_aside'] == 300.0
    assert result['set_aside_rate'] == 0.30
    assert result['jurisdiction'] == 'US'
    assert result['form'] == 'Schedule C'


def test_the_rate_is_always_disclosed(app, test_user):
    """A set-aside number without its rate is a number we cannot defend."""
    with app.app_context():
        result = compute_deductions(test_user, 2026)

    assert result['set_aside_rate'] is not None
    disclaimer = result['disclaimer'].lower()
    assert '30%' in disclaimer
    assert 'estimate' in disclaimer
    assert 'not tax advice' in disclaimer
    assert 'professional' in disclaimer


@pytest.mark.parametrize('phrase', [
    'you will save',
    'your tax bill',
    'guaranteed',
    'refund',
])
def test_disclaimer_never_overclaims(phrase):
    for rules in JURISDICTIONS.values():
        assert phrase not in rules['disclaimer'].lower()


def test_deprecated_aliases_still_carry_the_same_numbers(app, test_user):
    """Older clients (mobile, runway, goals) read the old key names."""
    _receipt(app, test_user, 400.0, 'Travel')

    with app.app_context():
        result = compute_deductions(test_user, 2026)

    assert result['estimated_deductions'] == result['potential_deductions']
    assert result['estimated_tax_savings'] == result['estimated_tax_set_aside']
    assert result['assumed_tax_rate'] == result['set_aside_rate']


def test_categories_carry_both_generic_and_us_line_keys(app, test_user):
    _receipt(app, test_user, 250.0, 'Marketing')

    with app.app_context():
        result = compute_deductions(test_user, 2026)

    row = result['categories'][0]
    assert row['reporting_line'] == row['schedule_c_line'] == '8'
    assert row['reporting_label'] == row['schedule_c_label'] == 'Advertising'
