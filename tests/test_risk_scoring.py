"""
Unit tests for utils/risk_scoring.py. Pure function, no Flask app or DB needed.
"""
from decimal import Decimal
from types import SimpleNamespace

from utils.risk_scoring import score_transaction


def _event(**overrides):
    base = {
        'amount': 100,
        'currency': 'USD',
        'merchant_category': 'retail',
        'country': 'US',
        'channel': 'card_present',
        'device_id': 'device-123',
        'narrative': 'in-store purchase',
    }
    base.update(overrides)
    return base


def test_low_risk_transaction_allows():
    result = score_transaction(_event())
    assert result['decision'] == 'allow'
    assert result['fraud_score'] == Decimal('0.05')
    assert result['aml_score'] == Decimal('0.05')
    assert result['signals'] == []


def test_large_transfer_signal_adds_aml_weight():
    result = score_transaction(_event(amount=10000))
    codes = [s['code'] for s in result['signals']]
    assert 'large_transfer' in codes
    assert result['aml_score'] == Decimal('0.40')  # 0.05 base + 0.35


def test_very_large_amount_adds_both_fraud_and_aml():
    result = score_transaction(_event(amount=25000))
    codes = [s['code'] for s in result['signals']]
    assert 'large_transfer' in codes
    assert 'very_large_amount' in codes
    assert result['fraud_score'] == Decimal('0.20')  # 0.05 base + 0.15
    assert result['aml_score'] == Decimal('0.55')    # 0.05 base + 0.35 + 0.15


def test_high_risk_country_signal():
    result = score_transaction(_event(country='ru'))  # lowercase input
    codes = [s['code'] for s in result['signals']]
    assert 'high_risk_country' in codes
    assert result['aml_score'] == Decimal('0.35')


def test_high_risk_merchant_category_is_case_insensitive():
    result = score_transaction(_event(merchant_category='Crypto_Exchange'))
    codes = [s['code'] for s in result['signals']]
    assert 'high_risk_merchant_category' in codes
    assert result['fraud_score'] == Decimal('0.30')  # 0.05 + 0.25
    assert result['aml_score'] == Decimal('0.15')    # 0.05 + 0.10


def test_card_not_present_without_device_triggers_signal():
    result = score_transaction(_event(channel='card_not_present', device_id=None))
    codes = [s['code'] for s in result['signals']]
    assert 'card_not_present_no_device' in codes
    assert result['fraud_score'] == Decimal('0.35')  # 0.05 + 0.30


def test_card_not_present_with_device_does_not_trigger_signal():
    result = score_transaction(_event(channel='card_not_present', device_id='device-456'))
    codes = [s['code'] for s in result['signals']]
    assert 'card_not_present_no_device' not in codes
    assert result['fraud_score'] == Decimal('0.05')


def test_wire_without_narrative_triggers_signal():
    result = score_transaction(_event(channel='wire', narrative=None))
    codes = [s['code'] for s in result['signals']]
    assert 'missing_payment_narrative' in codes
    assert result['aml_score'] == Decimal('0.20')  # 0.05 + 0.15


def test_card_present_without_narrative_does_not_trigger_narrative_signal():
    result = score_transaction(_event(channel='card_present', narrative=None))
    codes = [s['code'] for s in result['signals']]
    assert 'missing_payment_narrative' not in codes


def test_decision_thresholds():
    # unified well under the review threshold (0.45) -> allow
    allow_result = score_transaction(_event(amount=50))
    assert allow_result['unified_score'] < Decimal('0.45')
    assert allow_result['decision'] == 'allow'

    # very_large_amount + high_risk_country lands at 0.4925 -> review band
    review_result = score_transaction(_event(amount=25000, country='RU'))
    assert Decimal('0.45') <= review_result['unified_score'] < Decimal('0.8')
    assert review_result['decision'] == 'review'

    # stacking amount + country + merchant + card-not-present/no-device pushes to 0.84 -> block
    block_result = score_transaction(_event(
        amount=25000, country='RU', merchant_category='gambling',
        channel='card_not_present', device_id=None,
    ))
    assert block_result['unified_score'] >= Decimal('0.8')
    assert block_result['decision'] == 'block'


def test_scores_are_clipped_at_one():
    result = score_transaction(_event(
        amount=25000, country='RU', merchant_category='gambling',
        channel='card_not_present', device_id=None, narrative=None,
    ))
    assert result['fraud_score'] <= Decimal('1')
    assert result['aml_score'] <= Decimal('1')
    assert result['unified_score'] <= Decimal('1')


def test_accepts_object_with_attributes_not_just_dict():
    event_obj = SimpleNamespace(**_event(amount=12500, country='RU', merchant_category='crypto_exchange',
                                          channel='wire', device_id=None, narrative=None))
    result = score_transaction(event_obj)
    assert result['decision'] == 'review'


def test_matches_area44_sample_event_high_risk():
    """Regression test against Area44's evt_1001 sample payload."""
    result = score_transaction({
        'amount': 12500, 'currency': 'USD', 'merchant_category': 'crypto_exchange',
        'country': 'RU', 'channel': 'wire', 'device_id': None, 'narrative': None,
    })
    assert result['fraud_score'] == Decimal('0.30')
    assert result['aml_score'] == Decimal('0.95')
    assert result['unified_score'] == Decimal('0.5925')
    assert result['decision'] == 'review'


def test_matches_area44_sample_event_low_risk():
    """Regression test against Area44's evt_1002 sample payload."""
    result = score_transaction({
        'amount': 260.50, 'currency': 'USD', 'merchant_category': 'retail',
        'country': 'US', 'channel': 'card_not_present', 'device_id': None, 'narrative': None,
    })
    assert result['fraud_score'] == Decimal('0.35')
    assert result['aml_score'] == Decimal('0.05')
    assert result['decision'] == 'allow'
