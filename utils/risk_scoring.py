"""
Fraud / AML risk scoring engine for the Zeno Risk product.

Ported from the Area44 prototype's rule-based scorer. All thresholds and
weights are pulled into named constants (instead of magic numbers) so the
rules can be tuned without touching the scoring logic, and so analyst
feedback can eventually be used to inform threshold changes.
"""
from decimal import Decimal

SCORING_VERSION = 'v1'

ZERO = Decimal('0')
ONE = Decimal('1')

# --- Tunable thresholds and weights -----------------------------------------

AML_LARGE_TRANSFER_THRESHOLD = Decimal('10000')
AML_LARGE_TRANSFER_WEIGHT = Decimal('0.35')

VERY_LARGE_AMOUNT_THRESHOLD = Decimal('25000')
VERY_LARGE_AMOUNT_FRAUD_WEIGHT = Decimal('0.15')
VERY_LARGE_AMOUNT_AML_WEIGHT = Decimal('0.15')

HIGH_RISK_COUNTRIES = frozenset({'RU', 'IR', 'KP', 'SY', 'AF'})
HIGH_RISK_COUNTRY_AML_WEIGHT = Decimal('0.30')

HIGH_RISK_MERCHANT_CATEGORIES = frozenset({'gambling', 'crypto_exchange', 'money_services'})
HIGH_RISK_MERCHANT_FRAUD_WEIGHT = Decimal('0.25')
HIGH_RISK_MERCHANT_AML_WEIGHT = Decimal('0.10')

CARD_NOT_PRESENT_NO_DEVICE_WEIGHT = Decimal('0.30')

NARRATIVE_REQUIRED_CHANNELS = frozenset({'wire', 'crypto'})
MISSING_NARRATIVE_AML_WEIGHT = Decimal('0.15')

BASE_FRAUD_SCORE = Decimal('0.05')
BASE_AML_SCORE = Decimal('0.05')

FRAUD_WEIGHT_IN_UNIFIED = Decimal('0.55')
AML_WEIGHT_IN_UNIFIED = Decimal('0.45')

BLOCK_THRESHOLD = Decimal('0.8')
REVIEW_THRESHOLD = Decimal('0.45')


def score_transaction(event):
    """
    Score a transaction for fraud and AML risk.

    `event` may be a RiskEvent model instance or a dict exposing the same
    fields (amount, country, merchant_category, channel, device_id, narrative).

    Returns a dict matching RiskScore's columns:
    {fraud_score, aml_score, unified_score, decision, signals, scoring_version}
    (fraud_score/aml_score/unified_score are Decimal; signals is a list of
    {code, weight, description} dicts.)
    """
    amount = Decimal(str(_get(event, 'amount')))
    country = (_get(event, 'country') or '').upper()
    merchant_category = (_get(event, 'merchant_category') or '').lower()
    channel = _get(event, 'channel')
    device_id = _get(event, 'device_id')
    narrative = _get(event, 'narrative')

    signals = []
    fraud_score = BASE_FRAUD_SCORE
    aml_score = BASE_AML_SCORE

    if amount >= AML_LARGE_TRANSFER_THRESHOLD:
        aml_score += AML_LARGE_TRANSFER_WEIGHT
        signals.append(_signal(
            'large_transfer', AML_LARGE_TRANSFER_WEIGHT,
            f'Amount >= {AML_LARGE_TRANSFER_THRESHOLD}'
        ))

    if amount >= VERY_LARGE_AMOUNT_THRESHOLD:
        fraud_score += VERY_LARGE_AMOUNT_FRAUD_WEIGHT
        aml_score += VERY_LARGE_AMOUNT_AML_WEIGHT
        signals.append(_signal(
            'very_large_amount', VERY_LARGE_AMOUNT_FRAUD_WEIGHT + VERY_LARGE_AMOUNT_AML_WEIGHT,
            f'Amount >= {VERY_LARGE_AMOUNT_THRESHOLD}'
        ))

    if country in HIGH_RISK_COUNTRIES:
        aml_score += HIGH_RISK_COUNTRY_AML_WEIGHT
        signals.append(_signal(
            'high_risk_country', HIGH_RISK_COUNTRY_AML_WEIGHT,
            f'High-risk country: {country}'
        ))

    if merchant_category in HIGH_RISK_MERCHANT_CATEGORIES:
        fraud_score += HIGH_RISK_MERCHANT_FRAUD_WEIGHT
        aml_score += HIGH_RISK_MERCHANT_AML_WEIGHT
        signals.append(_signal(
            'high_risk_merchant_category',
            HIGH_RISK_MERCHANT_FRAUD_WEIGHT + HIGH_RISK_MERCHANT_AML_WEIGHT,
            f'High-risk merchant category: {merchant_category}'
        ))

    if channel == 'card_not_present' and not device_id:
        fraud_score += CARD_NOT_PRESENT_NO_DEVICE_WEIGHT
        signals.append(_signal(
            'card_not_present_no_device', CARD_NOT_PRESENT_NO_DEVICE_WEIGHT,
            'Card-not-present transaction with no device fingerprint'
        ))

    if channel in NARRATIVE_REQUIRED_CHANNELS and not narrative:
        aml_score += MISSING_NARRATIVE_AML_WEIGHT
        signals.append(_signal(
            'missing_payment_narrative', MISSING_NARRATIVE_AML_WEIGHT,
            f'{channel} transfer with no narrative/purpose given'
        ))

    fraud_score = _clip(fraud_score)
    aml_score = _clip(aml_score)
    unified_score = _clip((FRAUD_WEIGHT_IN_UNIFIED * fraud_score) + (AML_WEIGHT_IN_UNIFIED * aml_score))

    if unified_score >= BLOCK_THRESHOLD:
        decision = 'block'
    elif unified_score >= REVIEW_THRESHOLD:
        decision = 'review'
    else:
        decision = 'allow'

    return {
        'fraud_score': fraud_score,
        'aml_score': aml_score,
        'unified_score': unified_score,
        'decision': decision,
        'signals': signals,
        'scoring_version': SCORING_VERSION,
    }


def _clip(score):
    """Clamp a score to the [0, 1] range."""
    return max(ZERO, min(ONE, score))


def _signal(code, weight, description):
    return {'code': code, 'weight': float(weight), 'description': description}


def _get(event, field):
    """Read a field from either a model instance or a dict."""
    if isinstance(event, dict):
        return event.get(field)
    return getattr(event, field, None)
