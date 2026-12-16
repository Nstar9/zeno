"""Reviewers, and who may see whose books.

Least access is the whole point: a reviewer sees the customers assigned to
them and nothing else, nobody reviews their own books, and every grant,
assignment and removal is on the record. The API tests check the refusals as
carefully as the permissions, because a leak is a refusal that did not happen.
"""

import uuid
from datetime import date

import pytest
from flask_jwt_extended import create_access_token

from models import db, ClosePeriod, Receipt, ReviewerAssignment, StaffRole, User
from utils.close import open_period, submit_for_review
from utils.ledger import ACTOR_CUSTOMER
from utils.staff import (
    StaffError, assign_customer, can_review, grant_reviewer, is_reviewer, reviewable_customer_ids,
    revoke_reviewer, unassign_customer,
)

FOUNDER = 'founder@zeno.test'
REASON = 'Contract bookkeeper for the first pilot closes.'


@pytest.fixture(autouse=True)
def founder_emails(monkeypatch):
    monkeypatch.setenv('ADMIN_EMAILS', FOUNDER)


def _person(app, email, books=False):
    with app.app_context():
        user = User(email=email, full_name=email.split('@')[0].title())
        if books:
            user.subscription_status, user.plan_tier = 'active', 'books'
        db.session.add(user)
        db.session.commit()
        token = create_access_token(identity=str(user.id))
        return user.id, {'Authorization': f'Bearer {token}'}


def _month_in_review(app, customer_id):
    with app.app_context():
        db.session.add(Receipt(user_id=customer_id, vendor_name='Adobe', amount=54.99, currency='USD',
                               category='Software & Subscriptions', transaction_date=date(2026, 3, 10),
                               processing_status=Receipt.STATUS_MANUAL, is_verified=True))
        db.session.commit()
        period = open_period(customer_id, 2026, 3, today=date(2026, 9, 13))
        submit_for_review(period, ACTOR_CUSTOMER, customer_id)
        return period.id


@pytest.fixture
def people(app):
    founder, founder_h = _person(app, FOUNDER)
    reviewer, reviewer_h = _person(app, 'priya@bookkeeping.dev')
    mine, mine_h = _person(app, 'maya@studio.dev', books=True)
    theirs, theirs_h = _person(app, 'arjun@freelance.dev', books=True)
    return dict(founder=founder, founder_h=founder_h, reviewer=reviewer, reviewer_h=reviewer_h,
                mine=mine, mine_h=mine_h, theirs=theirs, theirs_h=theirs_h)


def _get(app, user_id):
    return db.session.get(User, user_id)


# --- the rules ---------------------------------------------------------------------

def test_a_reviewer_sees_only_assigned_customers(app, people):
    with app.app_context():
        reviewer = _get(app, people['reviewer'])
        founder = _get(app, people['founder'])
        assert not is_reviewer(reviewer) and not can_review(reviewer, people['mine'])

        grant_reviewer(reviewer, REASON, founder.id)
        assert is_reviewer(reviewer)
        assert not can_review(reviewer, people['mine'])       # a role is not access

        assign_customer(reviewer, _get(app, people['mine']), founder.id)
        assert can_review(reviewer, people['mine'])
        assert not can_review(reviewer, people['theirs'])
        assert reviewable_customer_ids(reviewer) == {people['mine']}

        assert can_review(founder, people['theirs'])          # founders see everyone...
        assert reviewable_customer_ids(founder) is None
        assert not can_review(founder, founder.id)            # ...except themselves


def test_nobody_reviews_their_own_books(app, people):
    with app.app_context():
        founder = _get(app, people['founder'])
        reviewer = _get(app, people['reviewer'])
        reviewer.subscription_status, reviewer.plan_tier = 'active', 'books'
        db.session.commit()
        grant_reviewer(reviewer, REASON, founder.id)
        with pytest.raises(StaffError):
            assign_customer(reviewer, reviewer, founder.id)
        assert not can_review(reviewer, reviewer.id)


def test_grants_and_assignments_need_reasons_and_make_sense(app, people):
    with app.app_context():
        founder = _get(app, people['founder'])
        reviewer = _get(app, people['reviewer'])
        with pytest.raises(StaffError):
            grant_reviewer(reviewer, 'short', founder.id)
        with pytest.raises(StaffError):
            grant_reviewer(founder, REASON, founder.id)        # founders already review everyone
        with pytest.raises(StaffError):
            assign_customer(reviewer, _get(app, people['mine']), founder.id)   # not a reviewer yet

        grant_reviewer(reviewer, REASON, founder.id)
        with pytest.raises(StaffError):
            grant_reviewer(reviewer, REASON, founder.id)       # already one

        free_user, _ = _person(app, 'free@studio.dev')
        with pytest.raises(StaffError):
            assign_customer(reviewer, _get(app, free_user), founder.id)   # nothing to review

        assign_customer(reviewer, _get(app, people['mine']), founder.id)
        with pytest.raises(StaffError):
            assign_customer(reviewer, _get(app, people['mine']), founder.id)
        with pytest.raises(StaffError):
            unassign_customer(reviewer, _get(app, people['mine']), 'no', founder.id)

        unassign_customer(reviewer, _get(app, people['mine']), 'Customer moved to another reviewer.', founder.id)
        assert not can_review(reviewer, people['mine'])
        ended = ReviewerAssignment.query.filter_by(reviewer_id=reviewer.id).one()
        assert ended.end_reason == 'Customer moved to another reviewer.' and ended.ended_by == str(founder.id)


def test_removing_a_reviewer_ends_every_assignment_and_keeps_history(app, people):
    with app.app_context():
        founder = _get(app, people['founder'])
        reviewer = _get(app, people['reviewer'])
        grant_reviewer(reviewer, REASON, founder.id)
        assign_customer(reviewer, _get(app, people['mine']), founder.id)
        assign_customer(reviewer, _get(app, people['theirs']), founder.id)

        revoke_reviewer(reviewer, 'Contract ended at the end of September.', founder.id)
        assert not is_reviewer(reviewer)
        assert not can_review(reviewer, people['mine']) and not can_review(reviewer, people['theirs'])
        assert ReviewerAssignment.query.filter_by(reviewer_id=reviewer.id, ended_at=None).count() == 0

        grant_reviewer(reviewer, 'Back for the October closes, same customers.', founder.id)
        assert StaffRole.query.filter_by(user_id=reviewer.id).count() == 2    # history, not overwrite
        assert not can_review(reviewer, people['mine'])                       # access is not restored silently


# --- through the API --------------------------------------------------------------------

def test_the_review_queue_holds_only_the_reviewers_customers(app, client, people):
    mine = _month_in_review(app, people['mine'])
    theirs = _month_in_review(app, people['theirs'])
    with app.app_context():
        founder, reviewer = _get(app, people['founder']), _get(app, people['reviewer'])
        grant_reviewer(reviewer, REASON, founder.id)
        assign_customer(reviewer, _get(app, people['mine']), founder.id)

    queue = client.get('/api/close/review-queue', headers=people['reviewer_h']).json['queue']
    assert [p['id'] for p in queue] == [str(mine)]

    founder_queue = client.get('/api/close/review-queue', headers=people['founder_h']).json['queue']
    assert {p['id'] for p in founder_queue} == {str(mine), str(theirs)}

    assert client.get('/api/close/review-queue', headers=people['mine_h']).status_code == 403


def test_a_reviewer_can_close_an_assigned_month_and_cannot_touch_any_other(app, client, people):
    mine = _month_in_review(app, people['mine'])
    theirs = _month_in_review(app, people['theirs'])
    with app.app_context():
        founder, reviewer = _get(app, people['founder']), _get(app, people['reviewer'])
        grant_reviewer(reviewer, REASON, founder.id)
        assign_customer(reviewer, _get(app, people['mine']), founder.id)

    h = people['reviewer_h']
    # Not assigned: indistinguishable from a month that does not exist.
    assert client.get(f'/api/close/periods/{theirs}', headers=h).status_code == 404
    assert client.post(f'/api/close/periods/{theirs}/sign-off', headers=h).status_code == 404
    assert client.get(f'/api/close/periods?user_id={people["theirs"]}', headers=h).status_code == 404

    detail = client.get(f'/api/close/periods/{mine}', headers=h).json
    assert 'by_exception' in detail['agent']                      # the reviewer's brief
    signed = client.post(f'/api/close/periods/{mine}/sign-off', headers=h)
    assert signed.status_code == 200 and signed.json['status'] == 'closed'

    # The customer still cannot sign off their own month.
    assert client.post(f'/api/close/periods/{theirs}/sign-off', headers=people['theirs_h']).status_code == 403


def test_a_removed_reviewer_loses_access_immediately(app, client, people):
    mine = _month_in_review(app, people['mine'])
    with app.app_context():
        founder, reviewer = _get(app, people['founder']), _get(app, people['reviewer'])
        grant_reviewer(reviewer, REASON, founder.id)
        assign_customer(reviewer, _get(app, people['mine']), founder.id)
    assert client.get(f'/api/close/periods/{mine}', headers=people['reviewer_h']).status_code == 200

    with app.app_context():
        revoke_reviewer(_get(app, people['reviewer']), 'Contract ended at the end of September.', people['founder'])
    assert client.get(f'/api/close/periods/{mine}', headers=people['reviewer_h']).status_code == 404
    assert client.get('/api/close/review-queue', headers=people['reviewer_h']).status_code == 403


def test_only_the_founder_manages_reviewers(app, client, people):
    body = {'reason': REASON}
    assert client.post(f'/api/admin/users/{people["reviewer"]}/reviewer', headers=people['mine_h'], json=body).status_code == 403

    granted = client.post(f'/api/admin/users/{people["reviewer"]}/reviewer', headers=people['founder_h'], json=body)
    assert granted.status_code == 201 and granted.json['reviewers'][0]['email'] == 'priya@bookkeeping.dev'

    refused = client.post(f'/api/admin/users/{people["reviewer"]}/reviewer', headers=people['founder_h'], json=body)
    assert refused.status_code == 400 and refused.json['code'] == 'STAFF_NOT_ALLOWED'

    assigned = client.post(f'/api/admin/reviewers/{people["reviewer"]}/customers', headers=people['founder_h'],
                           json={'customer_id': str(people['mine'])})
    assert assigned.status_code == 201
    assert assigned.json['reviewers'][0]['customers'][0]['email'] == 'maya@studio.dev'

    users = client.get('/api/admin/users', headers=people['founder_h']).json['users']
    assert next(u for u in users if u['id'] == str(people['reviewer']))['is_reviewer'] is True

    ended = client.delete(f'/api/admin/reviewers/{people["reviewer"]}/customers/{people["mine"]}',
                          headers=people['founder_h'], json={'reason': 'Moved to another reviewer.'})
    assert ended.status_code == 200 and ended.json['reviewers'][0]['customers'] == []

    removed = client.delete(f'/api/admin/users/{people["reviewer"]}/reviewer', headers=people['founder_h'],
                            json={'reason': 'Contract ended at the end of September.'})
    assert removed.status_code == 200 and removed.json['reviewers'] == []
    assert client.get('/api/admin/staff', headers=people['mine_h']).status_code == 403
