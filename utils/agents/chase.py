"""The chase agent: get what only the customer has, without becoming spam.

"You have 4 charges in March with no receipt. Here they are." One message,
one link, every open ask for the month in it -- then a follow-up, then a last
one, then it stops and tells the reviewer.

The rules, each one there because of how chasing goes wrong:

**At most three messages a month.** Day 0, day 3, day 7. After that a person
takes over; a fourth automated nag does not produce receipts, it produces
unsubscribes.

**Never twice.** Each send is recorded before it goes out, under a key unique
to the month and the attempt, so a retried task cannot send the same reminder
again. Missing one reminder is recoverable; duplicates teach people to ignore
all of them. (Same reasoning as utils/tax_reminders.)

**Never empty, never stale.** Nothing is sent when nothing is waiting, and
every message is composed from the request at send time, so a receipt added
this morning is not asked for this afternoon.

**Never silently unreachable.** If no channel can reach the customer, that is
written on the request where the reviewer will see it.
"""

import html
from datetime import datetime, timedelta

from flask import current_app

#: Days between messages: the second comes 3 days after the first, the third
#: 4 days after the second.
FOLLOW_UP_DAYS = (3, 4)
MAX_SENDS = 3
#: However the schedule works out, never two messages within this.
MIN_GAP = timedelta(hours=20)
#: Items listed in the message body. The link has the rest.
LIST_LIMIT = 8


def next_send_at(request):
    """When the next message is due, or None if no more will be sent."""
    from models import CloseRequest

    if request.status != CloseRequest.STATUS_OPEN or request.reminders_stopped_at:
        return None
    if request.sends >= MAX_SENDS:
        return None
    if not request.last_sent_at:
        return None     # due now; the agent's next run sends it
    gap = FOLLOW_UP_DAYS[min(request.sends - 1, len(FOLLOW_UP_DAYS) - 1)]
    return max(request.last_sent_at + timedelta(days=gap), request.last_sent_at + MIN_GAP)


def due(request, now):
    """(should_send, reason)."""
    from models import CloseRequest

    if request.status != CloseRequest.STATUS_OPEN:
        return False, 'nothing is waiting on the customer'
    if request.reminders_stopped_at:
        return False, 'the customer asked for no more reminders'
    if request.sends >= MAX_SENDS:
        return False, f'already asked {MAX_SENDS} times'
    upcoming = next_send_at(request)
    if upcoming and now < upcoming:
        return False, 'the next reminder is not due yet'
    return True, 'due'


def send_request(request, now=None):
    """Send the first message or a follow-up, if one is due. Returns what happened."""
    from models import db, CloseRequestItem, SentReminder, User
    from utils.messaging import ChannelError, get_channels

    now = now or datetime.utcnow()
    ok, why = due(request, now)
    if not ok:
        return {'sent': False, 'reason': why}

    user = db.session.get(User, request.user_id)
    waiting = request.items.filter_by(status=CloseRequestItem.STATUS_OPEN).all()
    if not waiting or user is None:
        return {'sent': False, 'reason': 'nothing is waiting on the customer'}

    channels = get_channels()
    reachable = [c for c in channels if c.available(user)]
    if not reachable:
        request.last_send_error = _unreachable_reason(channels)
        db.session.commit()
        return {'sent': False, 'reason': 'unreachable', 'error': request.last_send_error}

    attempt = request.sends + 1
    key = f'close-request:{request.id}:{attempt}'
    if SentReminder.query.filter_by(reminder_key=key).first() is not None:
        return {'sent': False, 'reason': 'already sent'}

    # Record first, then send. See the module docstring.
    db.session.add(SentReminder(user_id=user.id, reminder_key=key, kind='close_request'))
    request.sends = attempt
    request.last_sent_at = now
    request.first_sent_at = request.first_sent_at or now
    db.session.commit()

    message = compose(request, user, waiting, attempt)
    delivered, errors = [], []
    for channel in reachable:
        try:
            channel.send(user, message)
            delivered.append(channel.name)
        except ChannelError as exc:
            errors.append(f'{channel.name}: {exc}')
        except Exception as exc:
            current_app.logger.exception(f'chase: {channel.name} failed for request {request.id}')
            errors.append(f'{channel.name}: unexpected {type(exc).__name__}')

    request.last_channels = delivered
    request.last_send_error = '; '.join(errors)[:255] or None
    db.session.commit()

    current_app.logger.info(
        f'chase: request {request.id} attempt {attempt} via {delivered or "nothing"}'
    )
    return {'sent': bool(delivered), 'attempt': attempt, 'channels': delivered, 'errors': errors}


def _unreachable_reason(channels):
    configured = [c.name for c in channels if c.configured()]
    if not configured:
        return 'No message channel is configured, so Zeno could not ask this customer.'
    return ('Zeno could not reach this customer: '
            f'{", ".join(configured)} set up, but none can deliver to them.')


# --------------------------------------------------------------------------
# The message
# --------------------------------------------------------------------------

def _plural(n, word):
    return f'{n} {word}{"" if n == 1 else "s"}'


def _subject(month, count, attempt):
    things = _plural(count, 'thing')
    if attempt == 1:
        return f'{things} before {month} can close'
    if attempt >= MAX_SENDS:
        return f'Last reminder: {month} is waiting on {things}'
    return f'Still needed for {month}: {things}'


def _summary(items):
    from utils.agents.asks import ASKS, EVIDENCE

    receipts = sum(1 for i in items if ASKS.get(i.kind, {}).get('type') == EVIDENCE)
    questions = len(items) - receipts
    parts = []
    if receipts:
        parts.append(_plural(receipts, 'receipt'))
    if questions:
        parts.append(_plural(questions, 'quick question'))
    return ' and '.join(parts)


def compose(request, user, items, attempt):
    from utils.agents.asks import item_view, request_link, request_token
    from utils.messaging import Message

    month = request.period.period_start.strftime('%B %Y')
    name = (user.full_name or '').split(' ')[0] or 'there'
    link = request_link(request)
    views = [item_view(i) for i in items]
    shown, extra = views[:LIST_LIMIT], max(0, len(views) - LIST_LIMIT)
    subject = _subject(month, len(items), attempt)
    summary = _summary(items)

    intro = (
        f'To close {month}, your reviewer needs {summary} from you.'
        if attempt == 1 else
        f'{month} is still waiting on {summary}.'
    )
    closing = ('This is the last reminder for this month. After this, your reviewer will '
               'close it with what is there.') if attempt >= MAX_SENDS else ''

    rows_html = ''.join(
        f'<tr><td style="padding:10px 0;border-top:1px solid rgba(12,30,32,.08)">'
        f'<div style="font-weight:600;color:#0C1E20">{html.escape(v["vendor"] or "Untitled")}</div>'
        f'<div style="color:#5A6C6E;font-size:13px">{html.escape(v["date"] or "")} · '
        f'{html.escape(v["question"])}</div></td>'
        f'<td align="right" style="padding:10px 0;border-top:1px solid rgba(12,30,32,.08);'
        f'font-family:monospace;color:#0C1E20;white-space:nowrap">{html.escape(v["amount_text"] or "")}</td></tr>'
        for v in shown
    )
    more_html = (f'<p style="color:#5A6C6E;font-size:13px;margin:8px 0 0">'
                 f'…and {extra} more on the list.</p>') if extra else ''

    body_html = f"""<!DOCTYPE html>
<html><body style="margin:0;background:#FBFCFB;font-family:-apple-system,Segoe UI,Arial,sans-serif">
  <div style="max-width:560px;margin:0 auto;padding:32px 24px">
    <p style="font:600 13px monospace;letter-spacing:.1em;color:#0E8C80;margin:0 0 20px">ZENO</p>
    <h1 style="font-size:22px;color:#0C1E20;margin:0 0 8px">Hi {html.escape(name)},</h1>
    <p style="color:#2C3E40;font-size:15px;line-height:1.6;margin:0 0 20px">{html.escape(intro)}</p>
    <div style="background:#fff;border:1px solid rgba(12,30,32,.1);border-radius:14px;padding:8px 20px 12px;margin-bottom:22px">
      <table style="width:100%;font-size:14px;border-collapse:collapse">{rows_html}</table>
      {more_html}
    </div>
    <a href="{html.escape(link)}" style="display:inline-block;background:#0E8C80;color:#fff;text-decoration:none;font-weight:700;font-size:15px;padding:13px 22px;border-radius:10px">Open the list</a>
    <p style="color:#5A6C6E;font-size:13px;line-height:1.6;margin:18px 0 0">
      No sign-in needed. Take a photo of each receipt, or tap to answer.
      {html.escape(closing)}
    </p>
    <p style="color:#8A9A9C;font-size:12px;line-height:1.6;margin:28px 0 0">
      This link opens this month's list only. Do not forward it. Rather not get
      these reminders? You can turn them off from the list.
    </p>
  </div>
</body></html>"""

    lines = [f'- {v["vendor"] or "Untitled"}, {v["date"] or ""}, {v["amount_text"] or ""}: {v["question"]}'
             for v in shown]
    if extra:
        lines.append(f'…and {extra} more.')
    body_text = (
        f'Hi {name},\n\n{intro}\n\n' + '\n'.join(lines) +
        f'\n\nOpen the list (no sign-in needed): {link}\n' +
        (f'\n{closing}\n' if closing else '') +
        '\nThis link opens this month\'s list only. Do not forward it.\n'
    )

    return Message(
        subject=subject,
        html=body_html,
        text=body_text,
        template_params=[name, str(len(items)), month],
        link_suffix=request_token(request),
    )
