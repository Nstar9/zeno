"""What model calls cost, measured from the tokens they actually used.

Cost per document is the denominator of the plan: the close only gets cheaper
if reading a receipt does. So every model call is recorded (models.ModelCall)
with its tokens, and dollars are computed here, at report time.

Tokens are stored rather than dollars on purpose. Prices change and get
corrected; a price fixed in PRICES_PER_MILLION_TOKENS re-prices all of history
at once, where stored dollars would stay wrong forever. A call to a model with
no price listed is counted as unpriced and reported, never silently treated as
free.
"""

from collections import Counter, defaultdict

PURPOSE_RECEIPT = 'receipt_extraction'
PURPOSE_QUESTIONS = 'close_questions'

#: USD per million tokens: (input, output). Keep in step with
#: anthropic.com/pricing whenever a model is added or a price changes.
PRICES_PER_MILLION_TOKENS = {
    'claude-haiku-4-5-20251001': (1.00, 5.00),
    'claude-sonnet-4-6': (3.00, 15.00),
    'claude-sonnet-5': (3.00, 15.00),
    'claude-opus-4-8': (5.00, 25.00),
}


def cost_usd(model, input_tokens, output_tokens):
    """Dollars for one call, or None when the model has no price on file."""
    price = PRICES_PER_MILLION_TOKENS.get(model)
    if price is None:
        return None
    return (int(input_tokens or 0) * price[0] + int(output_tokens or 0) * price[1]) / 1_000_000


def add_calls(session, calls, purpose, user_id=None, subject_type=None, subject_id=None):
    """Add call records to the session. The caller commits, with the work they paid for."""
    from models import ModelCall

    for call in calls or []:
        if not isinstance(call, dict) or not call.get('model'):
            continue
        session.add(ModelCall(
            user_id=user_id,
            purpose=purpose,
            subject_type=subject_type,
            subject_id=subject_id,
            model=str(call['model'])[:80],
            outcome=call.get('outcome') or 'ok',
            input_tokens=int(call.get('input_tokens') or 0),
            output_tokens=int(call.get('output_tokens') or 0),
            latency_ms=int(call.get('latency_ms') or 0),
            error=str(call['error'])[:255] if call.get('error') else None,
        ))


def cost_summary(since=None):
    """Calls, tokens and dollars per purpose, and cost per document read.

    A receipt read by more than one call counts as escalated. Queue retries
    also add calls, so the escalation rate is an upper bound -- the honest
    direction for a cost number to err in.
    """
    from models import ModelCall

    query = ModelCall.query
    if since is not None:
        query = query.filter(ModelCall.created_at >= since)

    purposes, models = {}, Counter()
    per_subject = defaultdict(Counter)
    total, unpriced = 0.0, 0

    for call in query.all():
        entry = purposes.setdefault(call.purpose, {
            'calls': 0, 'errors': 0, 'input_tokens': 0, 'output_tokens': 0,
            'cost_usd': 0.0, 'unpriced_calls': 0,
        })
        entry['calls'] += 1
        entry['errors'] += call.outcome != 'ok'
        entry['input_tokens'] += call.input_tokens
        entry['output_tokens'] += call.output_tokens
        cost = cost_usd(call.model, call.input_tokens, call.output_tokens)
        if cost is None:
            entry['unpriced_calls'] += 1
            unpriced += 1
        else:
            entry['cost_usd'] += cost
            total += cost
        models[call.model] += 1
        if call.subject_id is not None:
            per_subject[call.purpose][call.subject_id] += 1

    for purpose, entry in purposes.items():
        subjects = per_subject[purpose]
        entry['subjects'] = len(subjects)
        entry['cost_per_subject_usd'] = round(entry['cost_usd'] / len(subjects), 6) if subjects else None
        entry['escalation_rate'] = (
            round(sum(1 for n in subjects.values() if n > 1) / len(subjects), 4) if subjects else None
        )
        entry['cost_usd'] = round(entry['cost_usd'], 6)

    return {
        'since': since.isoformat() + 'Z' if since else None,
        'total_usd': round(total, 6),
        'unpriced_calls': unpriced,
        'purposes': purposes,
        'models': dict(models),
    }
