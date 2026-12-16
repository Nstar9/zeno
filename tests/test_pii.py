"""Tests for card-number masking (utils/pii.py)."""

from utils.pii import mask_card_numbers, contains_card_number


# Luhn-valid test card numbers (these are the standard public test PANs).
VISA = '4111 1111 1111 1111'
VISA_NODELIM = '4111111111111111'
AMEX = '3782 822463 10005'          # 15 digits
MASTERCARD = '5555555555554444'


def test_masks_spaced_visa():
    out = mask_card_numbers(f'Paid with card {VISA} at store')
    assert '4111' not in out
    assert '1111' in out          # last 4 kept
    assert '****' in out
    assert not contains_card_number(out)


def test_masks_undelimited_pan():
    out = mask_card_numbers(f'card:{VISA_NODELIM}')
    assert VISA_NODELIM not in out
    assert out.endswith('1111')


def test_masks_amex_15_digits():
    out = mask_card_numbers(f'AMEX {AMEX}')
    assert '3782' not in out
    # Last 4 digits are preserved (regrouping into 4s may insert a space).
    assert out.replace(' ', '').endswith('0005')


def test_masks_mastercard():
    assert contains_card_number(MASTERCARD)
    out = mask_card_numbers(MASTERCARD)
    assert out.endswith('4444')
    assert '5555' not in out


def test_leaves_non_card_numbers_alone():
    # Invoice numbers, phone numbers, amounts — none pass Luhn, none masked.
    samples = [
        'Invoice #100200300',
        'Call 415 555 0198',
        'Total $1234.56 for 12 items',
        'Order 000000000000',   # all zeros passes Luhn(0) but is 12 digits < 13
    ]
    for s in samples:
        assert mask_card_numbers(s) == s, s
        assert not contains_card_number(s), s


def test_masks_multiple_cards_in_one_string():
    out = mask_card_numbers(f'{VISA} and also {MASTERCARD}')
    assert '4111' not in out and '5555' not in out
    assert out.count('1111') >= 1


def test_handles_non_string_and_empty():
    assert mask_card_numbers(None) is None
    assert mask_card_numbers('') == ''
    assert mask_card_numbers(12345) == 12345
    assert contains_card_number(None) is False


def test_rejects_luhn_invalid_16_digit_run():
    # 16 digits but fails Luhn -> not a card, left untouched.
    fake = '1234 5678 9012 3456'
    assert not contains_card_number(fake)
    assert mask_card_numbers(f'ref {fake}') == f'ref {fake}'
