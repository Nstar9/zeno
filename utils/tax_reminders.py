"""Estimated-tax deadline reminders.

Tax is the only thing in Zeno with a calendar that forces action. Nobody
urgently needs a tidier expense list; a self-employed person nine days from a
payment deadline urgently needs to know what they owe. This is the feature
that brings people back without spending anything on acquisition.

Three properties matter more than the email itself:

**Never twice.** A reminder sent twice reads as broken software, and this runs
daily. Every send is recorded before it goes out.

**Never empty.** We do not email someone "you owe $0" or write to an account
with no income recorded. An irrelevant reminder is worse than none, because it
teaches people to ignore the next one.

**Never a surprise.** The email says what the number is made of and links to
the working, because a figure arriving by email asking you to move money has
to be checkable.
"""

from datetime import date, datetime

from flask import current_app

from utils.tasks import task

#: Days before a deadline that are worth an email. Chosen so each one is
#: actionable: two weeks to gather anything missing, three days to actually
#: pay, and the morning of.
REMINDER_OFFSETS = (14, 3, 0)

TAX_DEADLINE_SWEEP = 'tax_deadline_sweep'
TAX_DEADLINE_REMINDER = 'tax_deadline_reminder'


def _reminder_key(user_id, due_date, days_before):
    """One key per user, per deadline, per offset. The idempotency anchor."""
    return f'tax:{user_id}:{due_date}:{days_before}'


def already_sent(user_id, due_date, days_before):
    from models import SentReminder

    return SentReminder.query.filter_by(
        reminder_key=_reminder_key(user_id, due_date, days_before)
    ).first() is not None


def mark_sent(user_id, due_date, days_before):
    """Record the send *before* dispatching.

    Deliberately pessimistic: if the email provider fails after this, the
    customer misses one reminder. If we recorded it after, a crash between
    sending and recording would send it again on tomorrow's run. Missing one
    is recoverable; duplicates erode trust in every future email.
    """
    from models import db, SentReminder

    db.session.add(SentReminder(
        user_id=user_id,
        reminder_key=_reminder_key(user_id, due_date, days_before),
        kind='tax_deadline',
    ))
    db.session.commit()


@task(TAX_DEADLINE_SWEEP)
def sweep_tax_deadlines(payload=None):
    """Daily: find everyone who should hear about a deadline, and queue them.

    The sweep only decides *who*. Each customer's estimate is computed in its
    own task, so one slow or failing account cannot hold up everyone else's
    reminder.
    """
    from models import User
    from utils.plan_limits import TAX, has_tier
    from utils.tasks import enqueue
    from utils.tax import JURISDICTIONS, next_payment_due

    today = (payload or {}).get('today')
    today = date.fromisoformat(today) if today else date.today()

    # Each country has its own calendar, and a presumptive taxpayer in India
    # has a shorter one. Work out every schedule once, then match each
    # customer to theirs.
    if not any(
        (due := next_payment_due(today=today, jurisdiction=code, scheme=scheme))
        and due['days_away'] in REMINDER_OFFSETS
        for code in JURISDICTIONS for scheme in (None, 'professional')
    ):
        current_app.logger.info(f'tax sweep {today}: no reminder day')
        return 0

    queued = 0
    for user in User.query.all():
        # Deadline reminders are part of what Zeno Tax is for.
        if not has_tier(user, TAX):
            continue
        due = _due_for(user, today)
        if not due or due['days_away'] not in REMINDER_OFFSETS:
            continue
        if already_sent(user.id, due['due_date'], due['days_away']):
            continue
        enqueue(TAX_DEADLINE_REMINDER, {
            'user_id': str(user.id),
            'due_date': due['due_date'],
            'days_away': due['days_away'],
            'quarter': due['quarter'],
            'label': due['label'],
            'payment_name': due['payment_name'],
            'covers': due['covers'],
            'cumulative_share': due['cumulative_share'],
        })
        queued += 1

    current_app.logger.info(f'tax sweep {today}: queued {queued} reminders')
    return queued


def _due_for(user, today):
    """The next deadline on this customer's own calendar."""
    from models import BusinessProfile
    from utils.tax import current_tax_year, get_jurisdiction, jurisdiction_for, next_payment_due, scheme_for

    code = jurisdiction_for(user.id)
    scheme = None
    if get_jurisdiction(code).get('schemes'):
        from utils.income import compute_income

        profile = BusinessProfile.query.filter_by(user_id=user.id).first()
        gross = compute_income(user.id, current_tax_year(code, today), code)['business_income']
        scheme = scheme_for(get_jurisdiction(code), profile, gross)['scheme']
    return next_payment_due(today=today, jurisdiction=code, scheme=scheme)


@task(TAX_DEADLINE_REMINDER)
def send_tax_deadline_reminder(payload):
    """Email one customer about one deadline."""
    import uuid as uuid_lib

    from models import db, User
    from utils.email_sender import send_email
    from utils.tax import compute_tax_estimate

    try:
        user_id = uuid_lib.UUID(str(payload['user_id']))
        due_date = payload['due_date']
        days_away = int(payload['days_away'])
    except (KeyError, ValueError, TypeError):
        current_app.logger.error(f'malformed tax reminder payload: {payload!r}')
        return False

    if already_sent(user_id, due_date, days_away):
        return False  # a retry after a successful send

    user = db.session.get(User, user_id)
    if not user:
        return False

    # The tax year the payment belongs to: the one that contains the month
    # before the deadline. (A US Q4 payment in January is for the year just
    # ended; India's March instalment is for the fiscal year still running.)
    from datetime import timedelta

    from utils.tax import jurisdiction_for, tax_year_for

    code = jurisdiction_for(user_id)
    estimate = compute_tax_estimate(user_id, tax_year_for(code, date.fromisoformat(due_date) - timedelta(days=30)), code)

    # Nothing earned means nothing owed, and an email about $0 teaches people
    # to ignore the next one.
    if estimate['business_income'] <= 0:
        current_app.logger.info(f'tax reminder skipped for {user_id}: no income recorded')
        return False

    mark_sent(user_id, due_date, days_away)

    subject = _subject(days_away, payload.get('quarter'), payload.get('label'), payload.get('payment_name'))
    send_email(
        to_email=user.email,
        subject=subject,
        html_body=_html(user, estimate, payload),
        text_body=_text(user, estimate, payload),
    )
    current_app.logger.info(f'tax reminder sent to {user_id} ({days_away} days out)')
    return True


def _subject(days_away, quarter, label=None, payment_name=None):
    name = payment_name or 'estimated tax'
    label = label or (f'Q{quarter}' if quarter else None)
    money_by = f'{label} {name}' if label else name
    money_by = money_by[0].upper() + money_by[1:]
    if days_away == 0:
        return f'{money_by} is due today'
    if days_away == 1:
        return f'{money_by} is due tomorrow'
    return f'{money_by} is due in {days_away} days'


def _money(value, currency=None):
    symbol = {'INR': '₹', 'EUR': '€', 'GBP': '£'}.get(currency, '$')
    return f'{symbol}{value:,.2f}'


def _html(user, estimate, payload):
    frontend = current_app.config.get('FRONTEND_URL', 'https://zeno.example.com').rstrip('/')
    name = (user.full_name or '').split(' ')[0] or 'there'
    review = estimate['income_needs_review_count']
    share = float(payload.get('cumulative_share') or 1.0)
    due_by_then = round(estimate['estimated_set_aside'] * share, 2)
    share_note = (
        f'<p style="margin:0 0 16px;color:#5A6C6E;font-size:14px;line-height:1.6">'
        f'{round(share * 100)}% of the year\'s estimate is due by this date: '
        f'about {_money(due_by_then, estimate.get("currency"))}, less what you have already paid.</p>'
    ) if share < 1 else ''

    review_note = ''
    if review:
        review_note = (
            f'<p style="margin:0 0 16px;color:#5A6C6E;font-size:14px;line-height:1.6">'
            f'{review} deposit{"s" if review != 1 else ""} still need'
            f'{"" if review != 1 else "s"} a look — worth '
            f'{_money(estimate["income_needs_review_amount"])} of income. '
            f'Sorting those will sharpen this number.</p>'
        )

    return f"""<!DOCTYPE html>
<html><body style="margin:0;background:#FBFCFB;font-family:-apple-system,Segoe UI,Arial,sans-serif">
  <div style="max-width:560px;margin:0 auto;padding:32px 24px">
    <p style="font:600 13px monospace;letter-spacing:.1em;color:#0E8C80;margin:0 0 20px">ZENO</p>

    <h1 style="font-size:22px;color:#0C1E20;margin:0 0 6px">Hi {name}, {_subject(int(payload['days_away']), payload.get('quarter'), payload.get('label'), payload.get('payment_name')).lower()}.</h1>
    <p style="color:#5A6C6E;font-size:14px;margin:0 0 24px">
      Due {payload['due_date']} · covers {payload.get('covers', 'this quarter')}
    </p>

    <div style="background:#fff;border:1px solid rgba(12,30,32,.1);border-radius:14px;padding:22px;margin-bottom:20px">
      <p style="font:600 11px monospace;letter-spacing:.12em;color:#748587;margin:0 0 8px">ESTIMATED SET-ASIDE</p>
      <p style="font-size:34px;font-weight:700;color:#0A6B62;margin:0 0 4px">{_money(estimate['estimated_set_aside'], estimate.get('currency'))}</p>
      <p style="color:#748587;font-size:13px;margin:0 0 18px">
        at {round(estimate['set_aside_rate'] * 100)}% of {'taxable' if estimate.get('rate_is_effective') else 'net'} profit
      </p>
      <table style="width:100%;font-size:14px;color:#2C3E40;border-collapse:collapse">
        <tr><td style="padding:5px 0">Income</td><td align="right">{_money(estimate['business_income'], estimate.get('currency'))}</td></tr>
        <tr><td style="padding:5px 0">Potential deductions</td><td align="right">− {_money(estimate['potential_deductions'], estimate.get('currency'))}</td></tr>
        <tr style="border-top:1px solid rgba(12,30,32,.08)"><td style="padding:8px 0"><strong>{'Taxable profit' if estimate.get('rate_is_effective') else 'Net profit'}</strong></td>
            <td align="right"><strong>{_money(estimate['estimated_net_profit'], estimate.get('currency'))}</strong></td></tr>
      </table>
    </div>

    {share_note}
    {review_note}

    <a href="{frontend}/tax" style="display:inline-block;background:#0E8C80;color:#fff;text-decoration:none;font-weight:700;font-size:15px;padding:13px 22px;border-radius:10px">See the working</a>

    <p style="color:#8A9A9C;font-size:12px;line-height:1.6;margin:28px 0 0">
      {estimate['disclaimer']}
    </p>
    <p style="color:#8A9A9C;font-size:12px;margin:16px 0 0">
      Zeno does not file or pay anything on your behalf.
    </p>
  </div>
</body></html>"""


def _text(user, estimate, payload):
    frontend = current_app.config.get('FRONTEND_URL', 'https://zeno.example.com').rstrip('/')
    c = estimate.get('currency')
    return (
        f"{_subject(int(payload['days_away']), payload.get('quarter'), payload.get('label'), payload.get('payment_name'))}\n"
        f"Due {payload['due_date']}, covering {payload.get('covers', 'this quarter')}.\n\n"
        f"Estimated set-aside: {_money(estimate['estimated_set_aside'], c)}\n"
        f"  Income:               {_money(estimate['business_income'], c)}\n"
        f"  Potential deductions: {_money(estimate['potential_deductions'], c)}\n"
        f"  Net profit:           {_money(estimate['estimated_net_profit'], c)}\n\n"
        f"See the working: {frontend}/tax\n\n"
        f"{estimate['disclaimer']}\n"
        f"Zeno does not file or pay anything on your behalf.\n"
    )
