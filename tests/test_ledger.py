"""The append-only ledger.

State says the vendor is "Blue Bottle Coffee". This says who decided that,
how sure they were, and what it said before. The tests are mostly about
properties rather than behaviour, because the value of an audit trail is
entirely in the properties: complete, attributed, and impossible to rewrite.
"""

from datetime import date

import pytest
from sqlalchemy.exc import InternalError, OperationalError, ProgrammingError

from models import db, LedgerEvent, Receipt, User
from utils.ledger import (
    ACTOR_CUSTOMER,
    ACTOR_MODEL,
    ACTOR_RULE,
    ACTOR_SYSTEM,
    CHANGED,
    CREATED,
    actor,
    current_actor,
    explain,
    history_for,
)


@pytest.fixture(autouse=True)
def clean_ledger(app):
    yield
    with app.app_context():
        db.session.execute(db.text('DELETE FROM ledger_events'))
        db.session.commit()


def _receipt(app, user_id, **kwargs):
    fields = dict(
        vendor_name='Blue Bottle Coffee', amount=10.62,
        category='Meals & Entertainment', transaction_date=date(2026, 3, 4),
        currency='USD', image_url=f'{user_id}/x.jpg',
    )
    fields.update(kwargs)
    with app.app_context():
        receipt = Receipt(user_id=user_id, **fields)
        db.session.add(receipt)
        db.session.commit()
        return receipt.id


# --- capture is automatic --------------------------------------------------

def test_creating_a_receipt_is_recorded(app, test_user):
    receipt_id = _receipt(app, test_user)
    with app.app_context():
        events = history_for('receipt', receipt_id)
    assert len(events) == 1
    assert events[0].action == CREATED


def test_changing_a_field_records_before_and_after(app, test_user):
    receipt_id = _receipt(app, test_user)

    with app.app_context():
        receipt = db.session.get(Receipt, receipt_id)
        receipt.category = 'Travel'
        db.session.commit()

        changes = [e for e in history_for('receipt', receipt_id) if e.action == CHANGED]

    assert len(changes) == 1
    assert changes[0].field == 'category'
    assert changes[0].old_value == 'Meals & Entertainment'
    assert changes[0].new_value == 'Travel'


def test_nothing_is_recorded_when_nothing_changed(app, test_user):
    """Assigning the same value is not a decision and must not look like one."""
    receipt_id = _receipt(app, test_user)

    with app.app_context():
        receipt = db.session.get(Receipt, receipt_id)
        receipt.category = 'Meals & Entertainment'   # unchanged
        db.session.commit()
        changes = [e for e in history_for('receipt', receipt_id) if e.action == CHANGED]

    assert changes == []


def test_bookkeeping_columns_are_not_audited(app, test_user):
    """updated_at moving is noise. A trail buried in noise does not get read."""
    receipt_id = _receipt(app, test_user)

    with app.app_context():
        receipt = db.session.get(Receipt, receipt_id)
        receipt.notes = 'a note'
        db.session.commit()
        fields = {e.field for e in history_for('receipt', receipt_id) if e.field}

    assert 'notes' in fields
    assert 'updated_at' not in fields
    assert 'user_id' not in fields


def test_capture_needs_no_call_at_the_mutation_site(app, test_user):
    """The reason this is a flush hook rather than an explicit call: a trail
    with gaps is worse than none, because the gaps are invisible."""
    with app.app_context():
        receipt = Receipt(user_id=test_user, vendor_name='Untracked Write')
        db.session.add(receipt)
        db.session.commit()
        assert history_for('receipt', receipt.id)


# --- attribution -----------------------------------------------------------

def test_an_unattributed_change_is_the_system_not_a_person(app, test_user):
    """Defaulting rather than raising: a missing actor must never be the
    reason a customer's edit fails. It shows up as 'system', which is visible
    and fixable."""
    receipt_id = _receipt(app, test_user)
    with app.app_context():
        assert history_for('receipt', receipt_id)[0].actor_kind == ACTOR_SYSTEM


def test_a_model_decision_carries_its_confidence(app, test_user):
    receipt_id = _receipt(app, test_user, vendor_name=None)

    with app.app_context():
        with actor(ACTOR_MODEL, actor_id='receipt-extractor',
                   detail={'confidence': 0.93}, reason='Read from the document'):
            receipt = db.session.get(Receipt, receipt_id)
            receipt.vendor_name = 'Blue Bottle Coffee'
            db.session.commit()

        event = [e for e in history_for('receipt', receipt_id) if e.field == 'vendor_name'][0]

    assert event.actor_kind == ACTOR_MODEL
    assert event.detail['confidence'] == 0.93
    assert event.reason == 'Read from the document'


def test_a_model_and_a_person_are_distinguishable(app, test_user):
    """The distinction that decides whether a later run may overwrite a value."""
    receipt_id = _receipt(app, test_user, category=None)

    with app.app_context():
        with actor(ACTOR_MODEL, detail={'confidence': 0.6}):
            db.session.get(Receipt, receipt_id).category = 'Other'
            db.session.commit()
        with actor(ACTOR_CUSTOMER, actor_id=str(test_user)):
            db.session.get(Receipt, receipt_id).category = 'Travel'
            db.session.commit()

        kinds = [e.actor_kind for e in history_for('receipt', receipt_id) if e.field == 'category']

    assert kinds == [ACTOR_MODEL, ACTOR_CUSTOMER]


def test_actor_context_is_restored_after_the_block(app):
    with app.app_context():
        assert current_actor()['kind'] == ACTOR_SYSTEM
        with actor(ACTOR_RULE, actor_id='income-classifier'):
            assert current_actor()['kind'] == ACTOR_RULE
            with actor(ACTOR_CUSTOMER):
                assert current_actor()['kind'] == ACTOR_CUSTOMER
            assert current_actor()['kind'] == ACTOR_RULE
        assert current_actor()['kind'] == ACTOR_SYSTEM


def test_an_unknown_actor_is_refused():
    with pytest.raises(ValueError, match='unknown actor'):
        actor('whoever')


# --- immutability, enforced by the database -------------------------------

def test_history_cannot_be_rewritten(app, test_user):
    """The property the whole thing rests on.

    Enforced by a trigger, not by convention: an audit trail that can be
    quietly edited is not an audit trail, and 'we promise not to' is not a
    control.
    """
    receipt_id = _receipt(app, test_user)

    with app.app_context():
        event = history_for('receipt', receipt_id)[0]
        with pytest.raises((InternalError, OperationalError, ProgrammingError)) as caught:
            db.session.execute(
                db.text('UPDATE ledger_events SET new_value = :v WHERE id = :i'),
                {'v': 'tampered', 'i': str(event.id)},
            )
            db.session.commit()
        assert 'append-only' in str(caught.value).lower()
        db.session.rollback()


def test_erasing_a_customer_still_erases_their_trail(app):
    """Append-only is not an excuse to keep someone's data after they ask for
    it to be deleted. The cascade must still work."""
    with app.app_context():
        user = User(email='erase-me@example.com', full_name='Erase Me')
        user.set_password('TestPassword123')
        db.session.add(user)
        db.session.commit()
        user_id = user.id

        db.session.add(Receipt(user_id=user_id, vendor_name='Something'))
        db.session.commit()
        assert LedgerEvent.query.filter_by(user_id=user_id).count() > 0

        db.session.execute(db.text('DELETE FROM users WHERE id = :i'), {'i': str(user_id)})
        db.session.commit()

        assert LedgerEvent.query.filter_by(user_id=user_id).count() == 0


# --- the question it exists to answer -------------------------------------

def test_explain_answers_why_zeno_thinks_this(app, test_user):
    receipt_id = _receipt(app, test_user, category=None)

    with app.app_context():
        with actor(ACTOR_MODEL, actor_id='receipt-extractor',
                   detail={'confidence': 0.71}, reason='Read from the document'):
            db.session.get(Receipt, receipt_id).category = 'Other'
            db.session.commit()
        with actor(ACTOR_CUSTOMER, actor_id=str(test_user), reason='Corrected by hand'):
            db.session.get(Receipt, receipt_id).category = 'Travel'
            db.session.commit()

        answer = explain('receipt', receipt_id)

    category = answer['fields']['category']
    assert category['by'] == ACTOR_CUSTOMER
    assert category['from'] == 'Other' and category['to'] == 'Travel'
    assert category['reason'] == 'Corrected by hand'
    assert answer['created'] is not None


def test_the_endpoint_returns_a_readable_story(app, client, test_user, auth_headers):
    receipt_id = _receipt(app, test_user)

    with app.app_context():
        db.session.get(Receipt, receipt_id).category = 'Travel'
        db.session.commit()

    resp = client.get(f'/api/receipts/{receipt_id}/history', headers=auth_headers)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body['explanation']['fields']['category']['to'] == 'Travel'
    assert len(body['events']) >= 2


def test_one_customer_cannot_read_another_history(app, client, test_user, auth_headers):
    with app.app_context():
        other = User(email='other-owner@example.com', full_name='Other')
        other.set_password('TestPassword123')
        db.session.add(other)
        db.session.commit()
        theirs = Receipt(user_id=other.id, vendor_name='Private')
        db.session.add(theirs)
        db.session.commit()
        receipt_id = theirs.id

    assert client.get(f'/api/receipts/{receipt_id}/history',
                      headers=auth_headers).status_code == 404
