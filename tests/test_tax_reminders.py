"""Estimated-tax deadline reminders.

The sweep runs daily. Almost every test here protects against the two ways a
reminder system loses people's trust: sending the same thing twice, and
sending something irrelevant.
"""

from datetime import date

import pytest

from models import db, BankConnection, BankTransaction, SentReminder, User
from utils.crypto import encrypt_token
from utils.income import classify_user_transactions
from utils.tax_reminders import (
    REMINDER_OFFSETS,
    TAX_DEADLINE_REMINDER,
    already_sent,
    send_tax_deadline_reminder,
    sweep_tax_deadlines,
)
from utils.tasks import CollectingBackend, get_queue, reset_queue


@pytest.fixture
def collecting(app):
    with app.app_context():
        reset_queue()
        app._zeno_queue = CollectingBackend()
        yield app._zeno_queue
        reset_queue()


@pytest.fixture
def sent_emails(monkeypatch):
    sent = []
    import utils.email_sender
    monkeypatch.setattr(
        utils.email_sender, 'send_email',
        lambda to_email, subject, html_body, text_body=None: sent.append(
            {'to': to_email, 'subject': subject, 'html': html_body, 'text': text_body}
        ) or True,
    )
    return sent


def _earning_user(app, user_id, amount=-12000.00):
    """A paid user with real income, so a reminder is warranted."""
    with app.app_context():
        user = db.session.get(User, user_id)
        user.subscription_status = 'active'
        user.plan_tier = 'tax'
        conn = BankConnection(
            user_id=user_id, external_item_id=f'item-{user_id}',
            access_token_encrypted=encrypt_token('tok'), institution_name='Bank',
        )
        db.session.add(conn)
        db.session.commit()
        db.session.add(BankTransaction(
            user_id=user_id, connection_id=conn.id,
            external_transaction_id=f'in-{user_id}', name='STRIPE TRANSFER',
            amount=amount, date=date(2026, 6, 1),
        ))
        db.session.commit()
        classify_user_transactions(user_id)


# --- the sweep -------------------------------------------------------------

def test_the_sweep_only_fires_on_reminder_days(app, test_user, collecting):
    """Most days it should do nothing at all."""
    _earning_user(app, test_user)
    with app.app_context():
        assert sweep_tax_deadlines({'today': '2026-07-04'}) == 0
        assert collecting.queued == []


@pytest.mark.parametrize('today,days_out', [
    ('2026-09-01', 14),
    ('2026-09-12', 3),
    ('2026-09-15', 0),
])
def test_the_sweep_fires_at_each_offset(app, test_user, collecting, today, days_out):
    _earning_user(app, test_user)
    with app.app_context():
        assert sweep_tax_deadlines({'today': today}) == 1

    queued = collecting.queued[0]
    assert queued['task'] == TAX_DEADLINE_REMINDER
    assert queued['payload']['days_away'] == days_out
    assert days_out in REMINDER_OFFSETS


def test_free_users_are_not_reminded(app, test_user, collecting):
    """Deadline alerts are part of what Zeno Tax is for."""
    with app.app_context():
        assert sweep_tax_deadlines({'today': '2026-09-01'}) == 0


def test_the_sweep_skips_anyone_already_reminded(app, test_user, collecting, sent_emails):
    _earning_user(app, test_user)
    with app.app_context():
        sweep_tax_deadlines({'today': '2026-09-01'})
        send_tax_deadline_reminder(collecting.queued[0]['payload'])
        collecting.queued.clear()

        # Tomorrow's run, same deadline, same offset window.
        assert sweep_tax_deadlines({'today': '2026-09-01'}) == 0
        assert collecting.queued == []


# --- sending ---------------------------------------------------------------

def _payload(user_id, days_away=14, due='2026-09-15'):
    return {
        'user_id': str(user_id), 'due_date': due, 'days_away': days_away,
        'quarter': 3, 'covers': 'June – August',
    }


def test_a_reminder_is_sent_once_and_only_once(app, test_user, sent_emails):
    """The property that matters most. This handler runs on a daily sweep and
    is retried by the queue on failure."""
    _earning_user(app, test_user)
    with app.app_context():
        assert send_tax_deadline_reminder(_payload(test_user)) is True
        assert send_tax_deadline_reminder(_payload(test_user)) is False
        assert send_tax_deadline_reminder(_payload(test_user)) is False

    assert len(sent_emails) == 1


def test_different_offsets_are_separate_reminders(app, test_user, sent_emails):
    """Fourteen days out and three days out are two different, useful emails."""
    _earning_user(app, test_user)
    with app.app_context():
        send_tax_deadline_reminder(_payload(test_user, days_away=14))
        send_tax_deadline_reminder(_payload(test_user, days_away=3))

    assert len(sent_emails) == 2


def test_nobody_is_emailed_about_zero(app, test_user, sent_emails):
    """An irrelevant reminder teaches people to ignore the next one."""
    with app.app_context():
        user = db.session.get(User, test_user)
        user.subscription_status = 'active'
        user.plan_tier = 'tax'
        db.session.commit()

        assert send_tax_deadline_reminder(_payload(test_user)) is False

    assert sent_emails == []


def test_the_send_is_recorded_before_dispatch(app, test_user, monkeypatch):
    """Pessimistic on purpose: if the provider fails after we record it, one
    reminder is missed. If we recorded after, a crash would send it again."""
    _earning_user(app, test_user)

    import utils.email_sender

    def exploding(**kwargs):
        raise RuntimeError('provider down')

    monkeypatch.setattr(utils.email_sender, 'send_email', exploding)

    with app.app_context():
        with pytest.raises(RuntimeError):
            send_tax_deadline_reminder(_payload(test_user))

        # Recorded, so tomorrow's sweep does not try again.
        assert already_sent(test_user, '2026-09-15', 14)


def test_the_email_shows_its_working(app, test_user, sent_emails):
    """A number arriving by email asking you to move money has to be
    checkable."""
    _earning_user(app, test_user)
    with app.app_context():
        send_tax_deadline_reminder(_payload(test_user))

    email = sent_emails[0]
    for expected in ('Income', 'Potential deductions', 'Net profit', 'See the working'):
        assert expected in email['html']
    assert 'not tax advice' in email['html'].lower()
    # We must never imply we file or pay anything.
    assert 'does not file or pay' in email['html']
    assert 'due in 14 days' in email['subject']


@pytest.mark.parametrize('days_away,fragment', [
    (0, 'due today'), (1, 'due tomorrow'), (14, 'due in 14 days'),
])
def test_the_subject_reads_naturally(app, test_user, sent_emails, days_away, fragment):
    _earning_user(app, test_user)
    with app.app_context():
        send_tax_deadline_reminder(_payload(test_user, days_away=days_away))
    assert fragment in sent_emails[0]['subject']


@pytest.mark.parametrize('payload', [
    {}, {'user_id': 'nope'}, {'user_id': None, 'due_date': 'x', 'days_away': 'y'},
])
def test_a_malformed_payload_does_not_raise(app, payload, sent_emails):
    """Raising would retry an unroutable task five times to no purpose."""
    with app.app_context():
        assert send_tax_deadline_reminder(payload) is False


def test_reminder_keys_are_unique_in_the_database(app, test_user):
    """The constraint is the feature, not the code around it."""
    from sqlalchemy.exc import IntegrityError

    with app.app_context():
        db.session.add(SentReminder(
            user_id=test_user, reminder_key='tax:x:2026-09-15:14', kind='tax_deadline'
        ))
        db.session.commit()
        db.session.add(SentReminder(
            user_id=test_user, reminder_key='tax:x:2026-09-15:14', kind='tax_deadline'
        ))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()
