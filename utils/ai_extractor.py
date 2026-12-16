"""Reading a receipt: a fast model first, a strong one only when it matters.

Cost per document is the denominator of everything in the plan. Most receipts
are clean -- a cafe, a SaaS invoice, a fuel stop -- and a small, fast model
reads those as well as a large one. Paying the large model's price for every
one of them is money spent on documents that did not need it.

So every document is read by the fast model first, and goes to the strong
model only when that first reading cannot be trusted:

  * the fast model failed, or returned nothing usable;
  * a field the books cannot do without is missing -- amount, date, vendor;
  * the fast model says it is not sure (confidence below ESCALATE_BELOW).

ESCALATE_BELOW is not a number to set once and forget. `flask eval-routing`
runs both models over the labelled corpus and reports accuracy, share
escalated and cost per document at each candidate threshold, and recommends
the cheapest one that keeps the strong model's accuracy. Choose it from that
table, and choose again as the corpus grows.

Two things this module never does:

**Invent a value.** A date the model could not read is None, not today; a
category that does not clearly fit is None, not "Other". An invented date puts
a deduction in the wrong month, and a wrong value the customer trusts is worse
than a blank they fill in. (This module used to substitute both.)

**Hide what it did.** Every reading carries its route, the model that produced
it, why it escalated, and the tokens each call used -- so the ledger can say
which model said what, and cost per document is measured rather than guessed.
"""

import base64
import math
import re
import time
from datetime import date, datetime, timedelta
from io import BytesIO

import requests
from flask import current_app
from PIL import Image

FAST_MODEL = 'claude-haiku-4-5-20251001'
STRONG_MODEL = 'claude-sonnet-5'

#: Below this confidence the fast reading goes to the strong model.
#: Choose from `flask eval-routing`, not by feel.
ESCALATE_BELOW = 0.85

ROUTE_AUTO = 'auto'
ROUTE_FAST = 'fast'
ROUTE_STRONG = 'strong'
ROUTES = (ROUTE_AUTO, ROUTE_FAST, ROUTE_STRONG)

# Claude rejects base64 images over 5 MB
MAX_IMAGE_BYTES = 4_500_000
MAX_DIMENSION = 2000
MAX_PDF_BYTES = 30_000_000

# Image formats Claude accepts as-is; anything else gets re-encoded as JPEG
CLAUDE_IMAGE_TYPES = {'PNG': 'image/png', 'JPEG': 'image/jpeg', 'GIF': 'image/gif', 'WEBP': 'image/webp'}

EARLIEST_PLAUSIBLE_DATE = date(2000, 1, 1)

PROMPT = """Read this receipt or invoice and record what it says.

- vendor: the business that was paid, as printed.
- amount: the total actually paid, including tax and tip, as a number.
- currency: the ISO 4217 code (USD, INR, EUR, GBP...). Use the symbol and the country on the document if the code is not written out.
- date: the transaction date, as YYYY-MM-DD.
- category: the best fit from the allowed list, or null if none clearly fits.
- tax_amount: the tax charged on the document (GST, VAT, sales tax), as a number, or null if none is shown.
- tax_id: the seller's tax registration number as printed (a GSTIN in India, a VAT number in Europe), or null.
- invoice_number: the invoice or bill number as printed, or null.
- confidence: from 0 to 1, how sure you are of the least certain of amount, date and vendor.

Never guess. If a field cannot be read, use null. A blank is fixed in seconds; a wrong value gets trusted."""


class ExtractionError(Exception):
    """No usable reading. Carries the calls made, because failures cost money too."""

    def __init__(self, message, calls=None):
        super().__init__(message)
        self.calls = calls or []


def _categories():
    from utils.tax import SCHEDULE_C_MAP

    return list(SCHEDULE_C_MAP.keys())


def _tool():
    return {
        'name': 'record_receipt',
        'description': 'Record the fields read from the receipt.',
        'input_schema': {
            'type': 'object',
            'properties': {
                'vendor': {'type': ['string', 'null']},
                'amount': {'type': ['number', 'null']},
                'currency': {'type': ['string', 'null']},
                'date': {'type': ['string', 'null'], 'description': 'YYYY-MM-DD'},
                'category': {'type': ['string', 'null'], 'enum': _categories() + [None]},
                'tax_amount': {'type': ['number', 'null']},
                'tax_id': {'type': ['string', 'null']},
                'invoice_number': {'type': ['string', 'null']},
                'confidence': {'type': 'number'},
            },
            'required': ['vendor', 'amount', 'currency', 'date', 'category', 'confidence'],
        },
    }


# --------------------------------------------------------------------------
# The document
# --------------------------------------------------------------------------

def _prepare_image_for_claude(image_bytes):
    """Resize and compress image to stay under Claude's 5 MB limit."""
    img = Image.open(BytesIO(image_bytes))
    if len(image_bytes) <= MAX_IMAGE_BYTES and img.format in CLAUDE_IMAGE_TYPES:
        return base64.standard_b64encode(image_bytes).decode('utf-8'), CLAUDE_IMAGE_TYPES[img.format]
    if img.mode in ('RGBA', 'LA'):
        background = Image.new('RGB', img.size, (255, 255, 255))
        background.paste(img, mask=img.split()[-1])
        img = background
    elif img.mode != 'RGB':
        img = img.convert('RGB')

    if max(img.size) > MAX_DIMENSION:
        img.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.LANCZOS)

    quality = 85
    while quality >= 40:
        buf = BytesIO()
        img.save(buf, format='JPEG', quality=quality, optimize=True)
        if buf.tell() <= MAX_IMAGE_BYTES:
            return base64.standard_b64encode(buf.getvalue()).decode('utf-8'), 'image/jpeg'
        quality -= 10

    img.thumbnail((1200, 1200), Image.LANCZOS)
    buf = BytesIO()
    img.save(buf, format='JPEG', quality=60, optimize=True)
    return base64.standard_b64encode(buf.getvalue()).decode('utf-8'), 'image/jpeg'


def load_document(image_url):
    """The stored document as a Claude content block. Downloaded once per reading,
    however many models read it."""
    from utils.storage import sign_image_url

    response = requests.get(sign_image_url(image_url), timeout=30)
    response.raise_for_status()
    raw = response.content

    if raw.startswith(b'%PDF'):
        if len(raw) > MAX_PDF_BYTES:
            raise ExtractionError('PDF too large for AI extraction (over 30 MB)')
        return {
            'type': 'document',
            'source': {'type': 'base64', 'media_type': 'application/pdf',
                       'data': base64.standard_b64encode(raw).decode('utf-8')},
        }

    image_data, media_type = _prepare_image_for_claude(raw)
    return {'type': 'image', 'source': {'type': 'base64', 'media_type': media_type, 'data': image_data}}


# --------------------------------------------------------------------------
# One reading
# --------------------------------------------------------------------------

def normalize(raw, today=None):
    """A model's answer, reduced to values we would store. Anything doubtful is None."""
    today = today or date.today()
    raw = raw if isinstance(raw, dict) else {}

    vendor = str(raw.get('vendor') or '').strip()[:255] or None

    amount = None
    try:
        value = float(raw.get('amount'))
        if math.isfinite(value) and value > 0:
            amount = round(value, 2)
    except (TypeError, ValueError):
        pass

    currency = str(raw.get('currency') or '').strip().upper()
    currency = currency if re.fullmatch(r'[A-Z]{3}', currency) else None

    parsed_date = None
    try:
        read = datetime.strptime(str(raw.get('date') or '')[:10], '%Y-%m-%d').date()
        if EARLIEST_PLAUSIBLE_DATE <= read <= today + timedelta(days=1):
            parsed_date = read.isoformat()
    except ValueError:
        pass

    category = raw.get('category') if raw.get('category') in _categories() else None

    tax_amount = None
    try:
        value = float(raw.get('tax_amount'))
        # Tax is part of the total, never more than it.
        if math.isfinite(value) and 0 < value <= (amount or float('inf')):
            tax_amount = round(value, 2)
    except (TypeError, ValueError):
        pass
    tax_id = re.sub(r'[^A-Z0-9]', '', str(raw.get('tax_id') or '').upper())[:32] or None
    invoice_number = str(raw.get('invoice_number') or '').strip()[:64] or None

    try:
        confidence = min(max(float(raw.get('confidence')), 0.0), 1.0)
        if not math.isfinite(confidence):
            confidence = 0.0
    except (TypeError, ValueError):
        confidence = 0.0

    return {'vendor': vendor, 'amount': amount, 'currency': currency, 'date': parsed_date,
            'category': category, 'tax_amount': tax_amount, 'tax_id': tax_id,
            'invoice_number': invoice_number, 'confidence': confidence}


def checks(reading):
    """What is wrong with a reading, apart from how sure the model was."""
    missing = [label for field, label in (('amount', 'no amount'), ('date', 'no date'), ('vendor', 'no vendor'))
               if reading.get(field) in (None, '')]
    return missing


def problems(reading, threshold=ESCALATE_BELOW):
    found = checks(reading)
    if reading.get('confidence', 0) < threshold:
        found.append(f"confidence {reading.get('confidence', 0):.2f} is below {threshold:.2f}")
    return found


def read_receipt(client, block, model):
    """Ask one model. Returns (reading or None, call record)."""
    started = time.monotonic()
    call = {'model': model, 'input_tokens': 0, 'output_tokens': 0, 'latency_ms': 0,
            'outcome': 'ok', 'error': None}
    try:
        message = client.messages.create(
            model=model,
            max_tokens=512,
            tools=[_tool()],
            tool_choice={'type': 'tool', 'name': 'record_receipt'},
            messages=[{'role': 'user', 'content': [block, {'type': 'text', 'text': PROMPT}]}],
        )
    except Exception as exc:
        call.update(outcome='error', error=f'{type(exc).__name__}: {exc}'[:255],
                    latency_ms=int((time.monotonic() - started) * 1000))
        return None, call

    usage = getattr(message, 'usage', None)
    call.update(
        input_tokens=int(getattr(usage, 'input_tokens', 0) or 0),
        output_tokens=int(getattr(usage, 'output_tokens', 0) or 0),
        latency_ms=int((time.monotonic() - started) * 1000),
    )
    raw = next((getattr(b, 'input', None) for b in (message.content or [])
                if getattr(b, 'type', None) == 'tool_use'), None)
    if not isinstance(raw, dict):
        call.update(outcome='error', error='No structured reading was returned.')
        return None, call
    return normalize(raw), call


# --------------------------------------------------------------------------
# The route
# --------------------------------------------------------------------------

def _client():
    import anthropic

    api_key = current_app.config.get('CLAUDE_API_KEY')
    if not api_key:
        raise ExtractionError('CLAUDE_API_KEY is not configured')
    return anthropic.Anthropic(api_key=api_key)


def _with_meta(reading, route, model, reasons, calls):
    return {**reading, '_meta': {
        'route': route, 'model': model, 'escalated_because': reasons,
        'checks': checks(reading), 'calls': calls,
    }}


def extract_receipt_data(image_url, route=ROUTE_AUTO, client=None, threshold=None):
    """Read a stored receipt.

    Returns vendor, amount, currency, date, category and confidence, plus
    `_meta`: the route taken, the model whose reading this is, why it
    escalated, and every call made. `route` forces one model -- the eval
    harness uses that to compare them.
    """
    if route not in ROUTES:
        raise ValueError(f'unknown route: {route!r}')
    threshold = ESCALATE_BELOW if threshold is None else threshold
    client = client or _client()
    block = load_document(image_url)
    calls = []

    if route == ROUTE_STRONG:
        reading, call = read_receipt(client, block, STRONG_MODEL)
        calls.append(call)
        if reading is None:
            raise ExtractionError(f"AI extraction failed: {call['error']}", calls)
        return _with_meta(reading, ROUTE_STRONG, STRONG_MODEL, [], calls)

    fast, call = read_receipt(client, block, FAST_MODEL)
    calls.append(call)
    if route == ROUTE_FAST:
        if fast is None:
            raise ExtractionError(f"AI extraction failed: {call['error']}", calls)
        return _with_meta(fast, ROUTE_FAST, FAST_MODEL, [], calls)

    reasons = [f"fast model failed ({call['error']})"] if fast is None else problems(fast, threshold)
    if not reasons:
        return _with_meta(fast, ROUTE_FAST, FAST_MODEL, [], calls)

    strong, strong_call = read_receipt(client, block, STRONG_MODEL)
    calls.append(strong_call)
    if strong is not None:
        return _with_meta(strong, 'escalated', STRONG_MODEL, reasons, calls)

    if fast is not None:
        # An imperfect reading, marked by its own low confidence and missing
        # fields, is still better than none: the close detects what is
        # missing and asks the customer for it.
        return _with_meta(fast, 'escalation_failed', FAST_MODEL, reasons, calls)

    raise ExtractionError(f"AI extraction failed on both models: {strong_call['error']}", calls)
