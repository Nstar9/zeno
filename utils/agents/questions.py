"""The questions agent: every "what is this?" as one list, answered in advance.

A bookkeeper's worst email is fourteen separate questions. The customer's
worst experience is having to work out what "STAPLES #1142" was. So every
category and income question for the month goes into the one request, and
each arrives with the likely answer already selected.

Suggestions come from two places, in this order:

  1. **The customer's own history.** If they filed Staples as Office Supplies
     the last four times, that is the suggestion, and the reason says so.
     This is the strongest signal there is, and it costs nothing.
  2. **A model**, for what history cannot answer -- one call for the whole
     month, constrained to the same choices the customer sees, and required
     to say how sure it is. Anything it is not reasonably sure of is dropped
     rather than shown: a confident wrong suggestion gets confirmed without
     being read.

A suggestion is only ever a suggestion. Nothing here changes the books.
"""

import json
import re
import time
from collections import Counter

from flask import current_app

from utils.agents.asks import ASKS, CATEGORY, FLOW, FLOW_CHOICES, allowed_values, choices_for

PROPOSAL_MODEL = 'claude-sonnet-5'

#: History needs at least this many past decisions, this consistent, to count.
HISTORY_MIN = 2
HISTORY_AGREEMENT = 0.80

#: Below this, a model suggestion is not shown at all.
MODEL_MIN_CONFIDENCE = 0.55
MAX_ITEMS_PER_CALL = 40
MAX_REASON = 160

SOURCE_HISTORY = 'history'
SOURCE_MODEL = 'model'


def vendor_key(name):
    """A vendor name reduced to what identifies it.

    "STAPLES #1142", "Staples 0043" and "staples" are the same shop. Digits
    and punctuation are dropped because banks append store numbers and
    reference codes that differ on every charge.
    """
    words = re.sub(r'[^a-z]+', ' ', str(name or '').lower()).split()
    return ' '.join(words)


def customer_categories(user_id):
    """vendor -> Counter of categories that a *person* chose.

    A model-extracted category is not history -- counting it would have the
    agent agreeing with itself. A category counts when the customer typed the
    receipt in by hand, verified it, or when the ledger shows a customer or
    reviewer set it.
    """
    from sqlalchemy import or_

    from models import db, LedgerEvent, Receipt
    from utils.ledger import ACTOR_CUSTOMER, ACTOR_REVIEWER

    decided = db.session.query(LedgerEvent.subject_id).filter(
        LedgerEvent.user_id == user_id,
        LedgerEvent.subject_type == 'receipt',
        LedgerEvent.field == 'category',
        LedgerEvent.actor_kind.in_((ACTOR_CUSTOMER, ACTOR_REVIEWER)),
    )
    receipts = Receipt.query.filter(
        Receipt.user_id == user_id,
        Receipt.is_deleted.is_(False),
        Receipt.category.isnot(None),
        Receipt.category != '',
        or_(
            Receipt.is_verified.is_(True),
            Receipt.processing_status == Receipt.STATUS_MANUAL,
            Receipt.id.in_(decided),
        ),
    ).all()

    history = {}
    for r in receipts:
        key = vendor_key(r.vendor_name)
        if key:
            history.setdefault(key, Counter())[r.category] += 1
    return history


def customer_flows(user_id):
    """vendor -> Counter of what the customer said money from them was."""
    from models import BankTransaction
    from utils.income import SOURCE_USER

    history = {}
    for t in BankTransaction.query.filter_by(user_id=user_id, flow_source=SOURCE_USER).all():
        key = vendor_key(t.merchant_name or t.name)
        if key and t.flow_type:
            history.setdefault(key, Counter())[t.flow_type] += 1
    return history


def history_suggestion(counter):
    """(value, times, out_of) when history is consistent enough, else None."""
    if not counter:
        return None
    total = sum(counter.values())
    if total < HISTORY_MIN:
        return None
    value, times = counter.most_common(1)[0]
    if times / total < HISTORY_AGREEMENT:
        return None
    return value, times, total


def display_vendor(name):
    """A vendor as a person would say it: "STAPLES #1142" -> "STAPLES"."""
    cleaned = re.sub(r'[\s#*]*\d[\d\s\-]*$', '', str(name or '')).strip()
    return cleaned or (name or 'this vendor')


def _times(times, total):
    return f'the last {total} times' if times == total else f'{times} of the last {total} times'


def _flow_label(value):
    for choice in FLOW_CHOICES:
        if choice['value'] == value:
            return choice['label'].split(', ', 1)[-1]
    return value


def propose_for_request(request):
    """Fill in suggestions for this month's open questions. Returns how many."""
    from models import db, CloseRequestItem
    from utils.ledger import ACTOR_AGENT, actor

    open_items = request.items.filter_by(status=CloseRequestItem.STATUS_OPEN).all()
    needing = [
        i for i in open_items
        if ASKS.get(i.kind, {}).get('type') in (CATEGORY, FLOW) and not i.proposal
    ]
    if not needing:
        return 0

    categories = customer_categories(request.user_id)
    flows = customer_flows(request.user_id)
    made = 0

    with actor(ACTOR_AGENT, actor_id='questions-agent'):
        for item in needing:
            detail = item.exception.detail or {}
            vendor = display_vendor(detail.get('vendor'))
            kind = ASKS[item.kind]['type']
            history = (categories if kind == CATEGORY else flows).get(vendor_key(detail.get('vendor')))
            found = history_suggestion(history)
            if not found or found[0] not in allowed_values(item.kind):
                continue
            value, times, total = found
            if kind == CATEGORY:
                reason = f'You filed {vendor} as {value} {_times(times, total)}.'
            else:
                reason = f'You said money from {vendor} was "{_flow_label(value)}" {_times(times, total)}.'
            item.proposal = {
                'value': value, 'confidence': round(times / total, 2),
                'source': SOURCE_HISTORY, 'reason': reason,
            }
            made += 1

        remaining = [i for i in needing if not i.proposal]
        if remaining:
            for item, proposal in model_proposals(remaining[:MAX_ITEMS_PER_CALL], user_id=request.user_id).items():
                item.proposal = proposal
                made += 1

        db.session.commit()
    return made


# --------------------------------------------------------------------------
# The model
# --------------------------------------------------------------------------

SYSTEM_PROMPT = """You help a bookkeeper prepare a short list of questions for a small-business owner.

For each item, pick the most likely answer from that item's choices, using only what is given: the vendor or bank description, the amount and the date. Do not assume anything about the business beyond that.

Give a confidence between 0 and 1. If nothing clearly points to one answer, give a low confidence -- a wrong suggestion that looks certain is worse than none.

Each reason is one short, plain sentence the business owner will read, under 15 words, with no jargon. Example: "Staples mainly sells office and printing supplies."
"""

TOOL = {
    'name': 'suggest_answers',
    'description': 'Suggest the most likely answer for each item.',
    'input_schema': {
        'type': 'object',
        'properties': {
            'answers': {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'properties': {
                        'id': {'type': 'string'},
                        'value': {'type': 'string'},
                        'confidence': {'type': 'number'},
                        'reason': {'type': 'string'},
                    },
                    'required': ['id', 'value', 'confidence', 'reason'],
                },
            },
        },
        'required': ['answers'],
    },
}


def call_model(items_payload, user_id=None):
    """Ask the model. Returns its raw answers, or [] if it cannot be asked.

    Kept separate from validation so tests can stand in for the network while
    still exercising every check applied to what comes back.
    """
    import anthropic

    api_key = current_app.config.get('CLAUDE_API_KEY')
    if not api_key:
        return []

    from models import db
    from utils.model_costs import PURPOSE_QUESTIONS, add_calls

    client = anthropic.Anthropic(api_key=api_key)
    started = time.monotonic()
    call = {'model': PROPOSAL_MODEL, 'input_tokens': 0, 'output_tokens': 0, 'outcome': 'ok', 'error': None}
    try:
        response = client.messages.create(
            model=PROPOSAL_MODEL,
            max_tokens=2000,
            system=SYSTEM_PROMPT,
            tools=[TOOL],
            tool_choice={'type': 'tool', 'name': TOOL['name']},
            messages=[{'role': 'user', 'content': json.dumps({'items': items_payload})}],
        )
    except Exception as exc:
        call.update(outcome='error', error=f'{type(exc).__name__}: {exc}'[:255],
                    latency_ms=int((time.monotonic() - started) * 1000))
        add_calls(db.session, [call], PURPOSE_QUESTIONS, user_id=user_id)
        raise

    usage = getattr(response, 'usage', None)
    call.update(
        input_tokens=int(getattr(usage, 'input_tokens', 0) or 0),
        output_tokens=int(getattr(usage, 'output_tokens', 0) or 0),
        latency_ms=int((time.monotonic() - started) * 1000),
    )
    # Committed with the suggestions by the caller.
    add_calls(db.session, [call], PURPOSE_QUESTIONS, user_id=user_id)
    for block in response.content:
        if getattr(block, 'type', None) == 'tool_use':
            return (block.input or {}).get('answers') or []
    return []


def model_proposals(items, user_id=None):
    """{item: proposal} for the items the model is reasonably sure about."""
    from utils.pii import mask_card_numbers

    batch, payload = {}, []
    for n, item in enumerate(items, start=1):
        detail = item.exception.detail or {}
        ref = str(n)
        batch[ref] = item
        payload.append({
            'id': ref,
            'question': 'expense category' if ASKS[item.kind]['type'] == CATEGORY
                        else 'is this incoming money business income',
            'vendor_or_description': detail.get('vendor'),
            'amount': detail.get('amount'),
            'date': detail.get('date'),
            'choices': [c['value'] for c in choices_for(item.kind)],
        })

    try:
        answers = call_model(payload, user_id=user_id)
    except Exception as exc:
        # Suggestions are a convenience. The questions still go out without
        # them; a model outage must not stop anyone's close.
        current_app.logger.warning(f'questions agent: model unavailable: {type(exc).__name__}: {exc}')
        return {}

    proposals = {}
    for answer in answers if isinstance(answers, list) else []:
        if not isinstance(answer, dict):
            continue
        item = batch.get(str(answer.get('id')))
        if item is None or item in proposals:
            continue
        value = answer.get('value')
        if value not in allowed_values(item.kind):
            continue
        try:
            confidence = float(answer.get('confidence'))
        except (TypeError, ValueError):
            continue
        if not 0 <= confidence <= 1 or confidence < MODEL_MIN_CONFIDENCE:
            continue
        reason = mask_card_numbers(re.sub(r'\s+', ' ', str(answer.get('reason') or '')).strip())
        proposals[item] = {
            'value': value,
            'confidence': round(confidence, 2),
            'source': SOURCE_MODEL,
            'model': PROPOSAL_MODEL,
            'reason': reason[:MAX_REASON] or None,
        }
    return proposals
