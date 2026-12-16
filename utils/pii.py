"""
PII scrubbing helpers.

Right now this exists for one job: make sure we never persist a full payment
card number (PAN). Receipts often have card digits printed on them, and the AI
extractor or a user's free-text note can accidentally carry them into our
database. Storing PANs would drag us into full PCI-DSS scope, so we strip them
at the boundary (before anything is written) and keep only the last 4 digits.

The matcher is deliberately conservative: it only masks digit runs that both
look like a card (13-19 digits, optionally split by spaces or dashes) AND pass
the Luhn checksum. That keeps it from mangling invoice numbers, order IDs, or
phone numbers, which almost never satisfy Luhn.
"""

import re

# 13-19 digit runs, allowing single spaces or dashes between groups. We capture
# the whole run (including separators) so we can rebuild the masked version.
_CARD_CANDIDATE = re.compile(r'(?<![\d-])(?:\d[ -]?){12,18}\d(?![\d-])')


def _luhn_valid(digits: str) -> bool:
    """Return True if a string of digits passes the Luhn checksum."""
    if not digits.isdigit():
        return False
    total = 0
    # Walk right-to-left, doubling every second digit.
    for i, ch in enumerate(reversed(digits)):
        d = ord(ch) - 48
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def mask_card_numbers(text):
    """
    Replace any payment-card number in `text` with a masked form that keeps
    only the last 4 digits, e.g. "4111 1111 1111 1111" -> "**** **** **** 1111".

    Non-card digit runs are left untouched. Returns the input unchanged if it
    isn't a string.
    """
    if not text or not isinstance(text, str):
        return text

    def _replace(match):
        raw = match.group(0)
        digits = re.sub(r'\D', '', raw)
        if not (13 <= len(digits) <= 19) or not _luhn_valid(digits):
            return raw  # not actually a card number, leave it alone
        last4 = digits[-4:]
        # Rebuild in 4-digit groups so the masked value stays readable.
        masked_digits = ('*' * (len(digits) - 4)) + last4
        groups = [masked_digits[i:i + 4] for i in range(0, len(masked_digits), 4)]
        return ' '.join(groups)

    return _CARD_CANDIDATE.sub(_replace, text)


def contains_card_number(text):
    """True if `text` contains at least one Luhn-valid card number."""
    if not text or not isinstance(text, str):
        return False
    for match in _CARD_CANDIDATE.finditer(text):
        digits = re.sub(r'\D', '', match.group(0))
        if 13 <= len(digits) <= 19 and _luhn_valid(digits):
            return True
    return False
